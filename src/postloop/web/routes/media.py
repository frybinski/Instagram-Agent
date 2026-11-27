import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from procrastinate.exceptions import AlreadyEnqueued
from sqlalchemy.orm import Session

from postloop.adapters.upload_source import UploadSource
from postloop.jobs import tasks
from postloop.learning.schema import SCHEMA
from postloop.ports import SIGNED_LINK_TTL
from postloop.ports.types import SourceRef
from postloop.services import media
from postloop.services.media import AddResult
from postloop.web.deps import Auth, current_workspace, get_db, get_ports
from postloop.web.templating import render
from postloop.wiring import Ports

router = APIRouter()


def _render(request: Request, name: str, ports: Ports, **ctx: object) -> HTMLResponse:
    # Stored files are only ever reached through short-lived links.
    return render(
        request, name, 200, url=lambda key: ports.storage.signed_url(key, SIGNED_LINK_TTL), **ctx
    )


def _library(
    request: Request, auth: Auth, db: Session, ports: Ports, results: list[AddResult]
) -> HTMLResponse:
    assets = media.list_assets(db, auth.workspace.id)
    tags = media.effective_tags(db, auth.workspace.id, [a.id for a in assets])
    return _render(
        request, "media.html", ports, auth=auth, assets=assets, results=results, tags=tags
    )


def _tag_later(auth: Auth, asset_id: uuid.UUID) -> None:
    try:  # while one job for this picture waits, a second one would only cost twice
        tasks.tag_asset.configure(queueing_lock=f"tag-{asset_id}").defer(
            workspace_id=str(auth.workspace.id), asset_id=str(asset_id)
        )
    except AlreadyEnqueued:
        pass


@router.get("/media", response_class=HTMLResponse)
def library(
    request: Request,
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    return _library(request, auth, db, ports, [])


@router.post("/media", response_class=HTMLResponse)
def upload(
    request: Request,
    files: list[UploadFile],
    together: str = Form(""),
    partial: str = Form(""),
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    source = UploadSource(files)
    refs = [SourceRef("upload", ref) for ref in source.files]
    results = media.add_files(db, ports.storage, auth.workspace.id, source, refs, bool(together))
    for r in results:
        if r.asset and not r.duplicate:
            _tag_later(auth, r.asset.id)
    if partial:  # the upload script sends one file per request and shows each answer
        return _render(request, "_upload_results.html", ports, results=results)
    return _library(request, auth, db, ports, results)


@router.post("/media/series")
def make_series(
    asset_ids: list[uuid.UUID] = Form([]),
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    media.make_series(db, auth.workspace.id, asset_ids)
    return RedirectResponse("/media", status_code=303)


@router.post("/media/series/{series_id}/dissolve")
def dissolve_series(
    series_id: uuid.UUID,
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    media.dissolve_series(db, auth.workspace.id, series_id)
    return RedirectResponse("/media", status_code=303)


@router.get("/media/{asset_id}", response_class=HTMLResponse)
def detail(
    request: Request,
    asset_id: uuid.UUID,
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    asset = media.get_asset(db, auth.workspace.id, asset_id)
    if asset is None:
        raise HTTPException(404)
    series = media.list_assets(db, auth.workspace.id, asset.series_id) if asset.series_id else []
    return _render(
        request,
        "media_detail.html",
        ports,
        auth=auth,
        asset=asset,
        series=series,
        motif=media.effective_tags(db, auth.workspace.id, [asset.id])[asset.id].get("motif"),
        motifs=SCHEMA["motif"],
    )


@router.post("/media/{asset_id}/motif")
def correct_motif(
    asset_id: uuid.UUID,
    motif: str = Form(),
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    if not media.correct_motif(db, auth.workspace.id, asset_id, motif):
        raise HTTPException(404)
    return RedirectResponse(f"/media/{asset_id}", status_code=303)


@router.post("/media/{asset_id}/retag")
def retag(
    asset_id: uuid.UUID,
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    if not media.forget_model_tag(db, auth.workspace.id, asset_id):
        raise HTTPException(404)
    _tag_later(auth, asset_id)
    return RedirectResponse(f"/media/{asset_id}", status_code=303)


@router.post("/media/{asset_id}/delete")
def delete(
    asset_id: uuid.UUID,
    auth: Auth = Depends(current_workspace),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    if not media.delete_asset(db, ports.storage, auth.workspace.id, asset_id, auth.user.id):
        raise HTTPException(404)
    return RedirectResponse("/media", status_code=303)

"""Authenticated URL-only extraction API."""
import hashlib
import hmac
import os
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .engine import extract
from .navigation import discover


class ExtractRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    url:str=Field(max_length=2048)
    fields:list[str]|None=Field(default=None,max_length=5)
    instruction:str|None=Field(default=None,max_length=1000)
    query:str=Field(default="",max_length=1000)


class NavigationRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    url:str=Field(max_length=2048)
    query:str=Field(min_length=1,max_length=1000)
    fields:list[str]=Field(default_factory=lambda:["passages"],min_length=1,max_length=5)
    max_pages:int=Field(default=4,ge=1,le=10)
    order:str="priority"


def create_app(token=None):
    token=token or os.environ.get("DRISHTI_TOKEN","")
    if len(token)<24:
        raise ValueError("Configure DRISHTI_TOKEN with at least 24 characters.")
    expected=hashlib.sha256(token.encode()).digest()
    def auth(authorization:str=Header(default="")):
        scheme,_,value=authorization.partition(" ")
        if scheme.lower()!="bearer" or not hmac.compare_digest(expected,hashlib.sha256(value.encode()).digest()):
            raise HTTPException(401,"Valid bearer token required.")
    app=FastAPI(title="DRISHTI",version="0.3.0",dependencies=[Depends(auth)])
    from .policy import ExtractionError

    @app.exception_handler(UnicodeError)
    async def invalid_text(request,exc):
        return JSONResponse(status_code=422,content={"detail":"The request contains text that is not valid Unicode."})

    @app.post("/v1/extract")
    def extract_url(body:ExtractRequest):
        try:
            return extract(**body.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @app.post("/v1/discover")
    def navigate(body:NavigationRequest):
        try:
            return discover(**body.model_dump())
        except (ExtractionError,ValueError) as exc:
            raise HTTPException(422,str(exc)) from exc
    return app

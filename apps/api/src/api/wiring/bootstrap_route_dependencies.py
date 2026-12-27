"""Resolve the bootstrap container for routes (composition root)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from api.bootstrap.dependencies import BootstrapContainer


def get_bootstrap_container(request: Request) -> BootstrapContainer:
    return request.app.state.bootstrap_container


BootstrapContainerDep = Annotated[BootstrapContainer, Depends(get_bootstrap_container)]

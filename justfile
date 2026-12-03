set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

default:
    @just --list

build:
    uv build

test:
    uv run --locked --extra dev pytest -q tests

pdoc:
    uv run --locked --extra dev pdoc --output-dir api-doc trailstop

lint:
    uv run --locked --extra dev ruff check .

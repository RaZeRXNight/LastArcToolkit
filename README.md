# LastArcToolkit

This program was developed for the Last Arc Analogue Tactics TTRPG.

## Features

- Extract game data from Last Arc PDFs (Demo Version, Rules Cyclopedia, and Atlas & Gazetteer supplements).
- CLI interface to populate, reset, and query book data.
- Web User Interface with a multi-book Compendium.
- Create and manage Last Arc characters.
- Build and run monster encounters.
- Query the database for book elements via CLI or REST API.

## Installation

`uv tool install .` in the root directory of the project will install
LastArcToolkit as a CLI tool into your `PATH`.

## Deployment

Users can deploy the image using `compose.yml` at the root of the repo.
Copy `.env.example` to `.env` and configure your database connection URL before starting.

## How to Use

Common CLI commands:

- `LastArcToolkit --help` — show available commands and options.
- `LastArcToolkit database populate <file.pdf>` — parse the target PDF and persist its extracted sections into the database.
- `LastArcToolkit database reset` — drop and recreate every table in the database (use `--yes` to skip confirmation).
- `LastArcToolkit query <monsters|races|classes|equipage|skills|technicks|magick|magick_schools|high_arcana|performances>` — query the populated database (or pass `-p <file.pdf>` to parse a PDF directly).
- `LastArcToolkit web dev` / `LastArcToolkit web run` — serve the FastAPI backend and built Svelte frontend.

When serving the web application, copy `.env.example` to `.env` and set `LASTARC_DATABASE_URL` (defaults to local SQLite when unset).

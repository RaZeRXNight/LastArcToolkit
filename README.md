# LastArcToolkit

This program was developed for the Last Arc Analogue Tactics TTRPG.

## Features

- Extract Details from Last Arc PDF (Demo for now).
- CLI Interface to interact with features in said PDFs.
- Web User Interface.

## Installation

`uv tool install .` in the root directory of the project will install
LastArcToolkit as a cli tool into your PATH.

## How to Use

Executing the program through the CLI, here are some commands.

- `LastArcToolkit --help` will get you started.
- `LastArcToolkit database populate file.name` will populate the db by
parsing the target pdf (currently on the demo version).
- `LastArcToolkit database reset` Will Drop Every Table in your db.
- `LastArcToolkit query <monsters, races, etc>` will act as a CLI
to your populated database.

If serving the web application it'll need the `.env` file to be
copied from `.env.example`. You'll place the link to your database
in the environment file.

## Future Features

A Web User Interface that allows users to be able to do the following:

- Create and Manage a Character.
- Build Encounters and Run them.
- View a compendium of Entities in the TTRPG.
- Query the DB for book elements.

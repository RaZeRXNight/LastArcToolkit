# Command Line Interface

The Command Line Interface (CLI) lives within `src/lastarctoolkit/cli` with
commands being held within `src/lastarctoolkit/cli/commands`.

## Database Command

### Query

Queries the DB taking in arguments (subcommand element type), followed by optional
arguments. It currently supports the following categories:

- Monsters,
- Equipage
- Classes
- Races
- Technicks
- Magicks
- Skills

It uses a shared lib within `src/lastarctoolkit/shared/database_query.py` to abstract
away the logic of `src/lastarctoolkit/database/query/*`. This is to simplify the
integration of the FastAPI Endpoint of the same database queries.

### Parse

Parses the passed file, and populates the Database if the book is not already in
the database.

Further Information can be found within `docs/modules/dataExtractors.md` on how
the parsing is done.

### Reset

Resets the database, dropping all tables.

## Web

### Serve

Not Yet Documented

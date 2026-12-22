# Mini Search Engine

Local-first search for TXT, PDF, DOCX and configured websites with a persistent positional index, Boolean and phrase queries, BM25 ranking, snippets and optional AI answers.

[Docs](https://technodamo.github.io/mini-search-engine/) · [Source](https://github.com/TechnoDamo/mini-search-engine) · [API](http://127.0.0.1:8000/docs) · [Release](https://github.com/TechnoDamo/mini-search-engine/releases/tag/v1.0.0)

## Install · macOS and Linux

```sh
git clone https://github.com/TechnoDamo/mini-search-engine.git
cd mini-search-engine
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv sync --frozen --no-editable    # install locked project and Python environment
source .venv/bin/activate         # make search-engine available as a bare command
search-engine setup --seed        # initialize SQLite and add demo documents
search-engine configure-ai        # optional hidden prompt for the LLM provider key
search-engine serve               # start http://127.0.0.1:8000 in this terminal
```

Press Enter after pasting the LLM provider key. It is stored only in the Git-ignored `.env`. Skip `configure-ai` to run without AI. Keep this terminal open and run the remaining commands in another terminal.

## Uninstall

```sh
cd mini-search-engine
source .venv/bin/activate
search-engine uninstall    # remove database, .env, lock files and caches
```

## Server

```sh
# Start
cd mini-search-engine
source .venv/bin/activate
search-engine serve

# Stop
# press Ctrl+C in the terminal where serve is running

# Restart after uninstall
cd mini-search-engine
source .venv/bin/activate
search-engine setup --seed
search-engine serve
```

## Test corpus

Run with the server running:

```sh
cd mini-search-engine
source .venv/bin/activate
search-engine demo test-corpus                              # six topics + HTTPBin sample + collection
search-engine search "python testing" --mode and --no-ai   # AND search in the corpus
search-engine search "positional inverted index" --mode phrase --no-ai  # exact phrase
```

## Main workflows

```sh
# Add and manage documents
search-engine document add demo/python.txt --title "Python notes"   # upload TXT/PDF/DOCX
search-engine document list --limit 20 --offset 0                    # paginate documents
search-engine document show 1                                        # view document and metadata
search-engine document edit 1 demo/testing.txt                       # replace text from a file
search-engine document replace 1 demo/python.txt                     # replace original file
search-engine document delete 1                                      # delete globally

# Search
search-engine search "python testing" --mode or                      # any word
search-engine search "python testing" --mode and --no-ai             # all words, no AI
search-engine search "positional inverted index" --mode phrase       # exact normalized phrase
search-engine search "python" --source local --json                  # local sources, JSON output
search-engine search "python" --collection 1 --limit 10              # restrict to collection
search-engine live-search "python testing" --no-ai                   # refresh configured sources, then search

# Collections
search-engine collection create "Reading" --type mixed              # local, web or mixed
search-engine collection list --limit 20 --offset 0                  # list collections
search-engine collection add 1 1                                     # collection ID, document ID
search-engine collection remove 1 1                                  # remove local membership
search-engine collection edit 1 "Renamed" --type mixed               # rename or change type
search-engine collection impact 1                                    # shared vs exclusive documents
search-engine collection web-add 1 2                                 # collection ID, web resource ID
search-engine collection web-remove 1 2                              # remove or exclude web subtree
search-engine collection delete 1                                    # keep member documents by default
search-engine collection delete 1 --exclusive --shared --confirm     # delete shared documents too

# Websites
search-engine web add https://example.com/ --type website           # page, section or website
search-engine web list --limit 20 --offset 0                         # list web resources
search-engine web refresh 2                                          # queue refresh for resource 2
search-engine web refresh-all                                        # queue all full-coverage sources
search-engine web delete 2                                           # delete web resource

# Index and history
search-engine index rebuild                                          # queue full index rebuild
search-engine operation list --limit 20 --offset 0                   # background operations
search-engine operation show 1                                       # inspect status and result
search-engine operation cancel 1                                     # cancel queued or running work
search-engine activity list --limit 20 --offset 0                    # meaningful action history
search-engine activity clear                                         # clear activity history

# Help and configuration
search-engine configure-ai                                           # enter or replace provider key
search-engine --help                                                 # all commands
search-engine document --help                                        # options for one command group
```

## Configuration

Edit `config.toml` for ranking, crawler, storage and provider settings; restart the server after changes. Environment variables override `.env`, which overrides TOML. See [configuration](docs/development/configuration.md).

## Repository

![Repository map](docs/assets/diagrams/repository.svg)

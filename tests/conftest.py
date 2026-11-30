"""Run the tests in mock mode whatever the local `.env` says.

`load_dotenv` does not override variables already set, so this wins over `.env`.
"""

import os

os.environ["USE_MOCKS"] = "true"

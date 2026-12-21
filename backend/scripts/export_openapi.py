"""Write the OpenAPI schema for frontend type generation: python scripts/export_openapi.py [out]"""
import json
import sys
from pathlib import Path

from app.config import Settings
from app.main import create_app

out = Path(sys.argv[1] if len(sys.argv) > 1 else "../docs/openapi.json")
app = create_app(Settings(database_url="sqlite://"), scheduler=False)
out.write_text(json.dumps(app.openapi(), indent=2))
print(f"wrote {out}")

#!/usr/bin/env python3
"""Decode the embedded master app icon PNG into ``app/assets/app-icon.png``.

The GitHub connector used to maintain this repository cannot reliably upload
binary files (blobs land as base64 text), so the master PNG is carried here as
base64 text. On the CI runner this script decodes it, then ``tauri icon``
regenerates the full Windows / macOS / Linux icon set from it.
"""

import base64
from pathlib import Path

MASTER_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAYAAABccqhmAAAEvklEQVR42u3c0U3kSBiF0fpRhwAhQGIQFiQGIUAOzNNICGEJbJdd1fec112aoWfu57J3tm8aEOvGWwACAAgAIACAAAACAAgAIACAAAACAAgAMKNL4g99//j+6been7y93FXSz1vGDrlRKIOH3CCU0UNuDMrwITcEZfSQG4MyfMgNQRk/5EagDB9yQ1CGD7khKOOH3AiU8UNuBMrwITcEZfyQG4EyfsiNQBk/5EagjB9yI1DGD7kRKOOH3AiU8UNuBMr4ITcCZfyQGwEfCw7BytUfck8BZfyQG4EyfsiNgGcA4BmAqz8kngKcAMAJwNUfEk8BZfyQGwG3AOAWwNUfEk8BTgAQTADALYDjPyTeBjgBgBOAqz8kngKcAKB5CAi4BXD8h6TbACcAcAsACADgGYD7f8h4DuAEAG4BAAEABABoHgI2DwChXfODQCcAcAsACAAgAIAAAAIACAAgAMD1uHgLtnt9vl38Zw9PH4d/z731+hkQgKsd/vd/Z48RHTn6pe8rBgJg+CuGuCUEZw2/d9DwDCBi/Fu+fqTxz/DrQgCG/0P/29cZfWQiIADG3+n1ZhmXCAgA4aMSAQEwyJ1ed9YxiYAAED4iERAAo1z5+tcyHhEQAEAASL1qOgUIACAAgADgtgYBAAQAEABAAAABAAQAEACg+UxAWudP7/Xf6wWAsNEvfb0YuAUgaPzN5/87AXgLDP+n13YacAIgbPxOAwKA8YuAAAACQOzV3ylAAAgfvwgIACAAgAAQe/x2GyAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgAIACAAgAAAAgACAAgAIACAAAACAAgAIACAAAACAAgAIACAAAACAAgAIACAAAACAAgAIACAALDg9fnWrwMBAAQAEAC3AY7/CIAIGD8CAAiAU4CrPwIgAsbPb128BfNG4OHpw/BxAnAaMH6cAOIjsOZEYPQCgBMBbgEAAQAEABAAQAAAAQAEAGj+HgAs6fHXlHECAAQAEADHZT8PAgAIwJRXs/+vfy1XTVd/ASB0PMYvAIa58XVnHZHxCwChYzJ+ATDKnV9vllEZvwCIQKfXGX1cxi8AItD560cdmfE3/y9AegT+8hl8Wwaz5vsZPgIwQAj2HMzX1zoyBkYvAAw2EKPEMwBAAAABAAQAEABAAAABAAQA+KrWfNH94/untw7G8/ZyV04AgAAAAgAIAND2eAjYPAiENvsDQCcAcAsACADgGYDnAJBx/+8EAG4BALcAbgMg6vjvBABOANs5BcB8V38nAGgeAgJuAdwGQNLx3wkAnAD24xQA81z9dw+ACMA843cLAG4B9ucUAONf/Z0AwAmgD6cAGPvq3zUAIgBjj797AEQAxh2/ZwDgGUB/TgEw3tX/sACIAIw3/kMDIAIw1vgPD4AIwDjjPyUAIgBjjP+0AIgAnD/+UwMgAnDu+E8PgAjAeeMfIgAigPG3Fh0AIcDwBUAEMP70AIgAxh8eACHA8AVACDB8ARABjD8+AEKA4QuAGGD0AiAEGL4AiAFGLwCCgMELgChg7AIANB8LDggAIACAAAACAAgACAAgAIAAAAIABPgHC1bGXySoEN8AAAAASUVORK5CYII="
)


def main() -> None:
    app_dir = Path(__file__).resolve().parent.parent  # app/
    assets_dir = app_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    out = assets_dir / "app-icon.png"
    out.write_bytes(base64.b64decode(MASTER_PNG_B64))
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

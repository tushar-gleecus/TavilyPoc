# Integration and Modularity Guide

This project is now split into clear modules so a new developer can replace components without touching endpoint logic.

## Module layout

- `main.py`: thin ASGI entrypoint (`app = create_app()`).
- `app_factory.py`: app assembly and dependency wiring.
- `api/identify_router.py`: HTTP contract and plain-text response shaping.
- `services/identification_service.py`: orchestration logic.
- `repository/contracts.py`: repository protocol for storage swap.
- `repository/repository_factory.py`: backend selection by env.
- `adapters/tavily_adapter.py`: Tavily SDK integration details.

## Common integrations

### Replace storage

1. Implement `ProductRepositoryProtocol`.
2. Add backend switch in `repository/repository_factory.py`.
3. Set `PRODUCT_STORAGE_BACKEND=<your-backend>`.

### Replace Tavily adapter

1. Implement a class with `async research(prompt: str, ...)` returning `dict[str, Any] | None`.
2. Inject it into `IdentificationService`.

### Inject custom wiring in another host app

```python
from fastapi import FastAPI

from app_factory import create_app
from services.identification_service import IdentificationService

custom_service = IdentificationService(...)
app: FastAPI = create_app(service=custom_service)
```

## API behavior

- `/identify` returns **plain text only** (non-JSON).
- `/health` and `/example/product-master` remain unchanged.

## Run

```powershell
python -m uvicorn main:app --reload
```

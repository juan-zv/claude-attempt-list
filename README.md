# Walmart Cart Generator API

REST API that converts a list of grocery items into a single Walmart add-to-cart link.

Built with **FastAPI** + **httpx** (async), managed by **uv**.

## Project Structure

```
├── api.py           # FastAPI application (endpoints, middleware, schemas)
├── main.py          # Core async logic (search, parse, build cart URL)
├── pyproject.toml   # uv / pip dependencies
├── uv.lock          # Locked dependency versions
├── Dockerfile       # Production container image
└── .dockerignore
```

## Quick Start (Local)

```bash
# Install dependencies
uv sync

# Run the server
uv run uvicorn api:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

Interactive docs (Swagger UI): [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

## Endpoints

### `GET /health`

Liveness probe. Returns `{"status": "ok"}`.

### `POST /generate-cart`

Accepts an array of grocery search strings (1–50) and returns a Walmart add-to-cart URL with per-item details.

**Request:**

```bash
curl -X POST http://127.0.0.1:8000/generate-cart \
     -H "Content-Type: application/json" \
     -d '{"items": ["apples", "sourdough bread", "cheddar cheese"]}'
```

**Response:**

```json
{
  "cart_url": "https://affil.walmart.com/cart/addToCart?items=12345,67890,11111",
  "items_found": 3,
  "total_requested": 3,
  "estimated_total": 12.46,
  "found": [
    {
      "searched_item": "apples",
      "id": "12345",
      "name": "Gala Apples, 3 lb bag",
      "price": "$4.50",
      "url": "https://www.walmart.com/ip/12345"
    }
  ],
  "not_found": []
}
```

## Deploy with Docker

```bash
# Build the image
docker build -t walmart-cart-api .

# Run the container
docker run -p 8000:8000 walmart-cart-api
```

## Deploy to a Cloud Service

The Dockerfile is ready for **Google Cloud Run**, **Render**, **Railway**, or **Azure Container Apps**. Point your service to the repo, set the start command to:

```
uvicorn api:app --host 0.0.0.0 --port $PORT
```

Or simply let the platform build from the included `Dockerfile`.

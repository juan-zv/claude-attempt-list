# Walmart Cart Generator API

This project provides a robust solution for dynamically converting a textual list of grocery items into a single, comprehensive Walmart.com add-to-cart link. It consists of a functional internal module (`main.py`) which acts as the core engine, and a FastAPI-powered HTTP web server (`api.py`) exposing the functionality via REST.

## Features

- **Automated Searching:** Instantly searches Walmart's database for strings like `"whole milk"` or `"cheddar cheese"`.
- **Smart Link Aggregation:** Uses the retrieved item identifiers (usItemId) to assemble one streamlined cart URL encompassing all matching products.
- **Detailed Parsing:** Ingests the `__NEXT_DATA__` JSON block rendered natively on Walmart.com to extract precise product data, eliminating the need to parse raw generic HTML elements. 
- **Restful API via FastAPI:** Fully encapsulates the application logic in a developer-friendly HTTP API format, perfect to plug into front-ends and broader user-facing applications. 

## Requirements
Ensure you have an environment ready. You can use standard `pip` or tools like `uv`.

```bash
# General python requirements
pip install requests beautifulsoup4

# Specific requirements for the API
pip install fastapi uvicorn
```

## Running the API Application

1. **Start the API Server:**
   Execute `uvicorn` targeting the `api` module from your terminal. 

   ```bash
   uvicorn api:app --reload
   ```

2. **Access Interactive Documentation:**
   Once running, you can access the automatically generated Swagger UI built into FastAPI by opening your browser at:
   [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
   From there, you can interactively test the API's endpoints directly.

## Using the API via HTTP 

The API currently hosts a primary endpoint available at `POST /generate-cart`.

It accepts a simple JSON body representing the shopping list. It processes the list, outputs the status in the server console, and returns a fully detailed metadata JSON payload with the final `cart_url`.

### Example Request (cURL)

```bash
curl -X POST "http://127.0.0.1:8000/generate-cart" \
     -H "Content-Type: application/json" \
     -d '{"items": ["apples", "sourdough bread", "dragonfruit"]}'
```

### Example JSON Response

```json
{
  "cart_url": "https://affil.walmart.com/cart/addToCart?items=12345,67890",
  "items_found": 2,
  "total_requested": 3,
  "estimated_total": 7.98,
  "found_details": [
    {
      "id": "12345",
      "name": "Gala Apples, 3 lb bag",
      "price": "$4.50",
      "url": "https://www.walmart.com/ip/12345",
      "searched_item": "apples"
    },
    {
      "id": "67890",
      "name": "Fresh Baked Sourdough Bread",
      "price": "$3.48",
      "url": "https://www.walmart.com/ip/67890",
      "searched_item": "sourdough bread"
    }
  ],
  "not_found": [
    "dragonfruit"
  ]
}
```

## Running Locally via Scripts (Alternative)

If you only want to process a pre-configured list in Python manually:
1. Open `main.py`.
2. Edit the `GROCERY_LIST` array string constants.
3. Run `python main.py`
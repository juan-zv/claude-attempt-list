from typing import List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
from main import build_walmart_cart_url

app = FastAPI(title="Walmart Cart API", description="API to generate a Walmart add-to-cart link from a list of items.")

class GroceryListRequest(BaseModel):
    items: List[str]

class CartResponse(BaseModel):
    cart_url: str
    items_found: int
    total_requested: int
    estimated_total: float
    found_details: list
    not_found: List[str]

@app.post("/generate-cart", response_model=CartResponse)
async def generate_cart(request: GroceryListRequest):
    if not request.items:
        raise HTTPException(status_code=400, detail="The items list cannot be empty.")
    
    try:
        result_dict = build_walmart_cart_url(request.items, open_browser=False)
        
        if not result_dict["cart_url"]:
            raise HTTPException(status_code=404, detail="No items were found, couldn't generate a cart.")

        return CartResponse(
            cart_url=result_dict["cart_url"],
            items_found=result_dict["items_found"], 
            total_requested=result_dict["total_requested"],
            estimated_total=result_dict["estimated_total"],
            found_details=result_dict["found_details"],
            not_found=result_dict["not_found"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    # Run the server on port 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)
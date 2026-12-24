from typing import Annotated, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from twiggy_mcp import schemas as s
from twiggy_mcp.api_client import call

READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
DESTRUCTIVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False)


def register(mcp: FastMCP) -> None:
    @mcp.tool(name="search_restaurants", annotations=READ, description=(
        "Find restaurants in the user's city. Only dishes that are safe for the user's diet and allergens are "
        "ever returned, so an empty result can mean 'nothing safe matches'. Each restaurant lists its best "
        "matching dishes with prices, spice level and delivery ETA. Use dish_query for dish words "
        "(e.g. 'paneer'), query for a restaurant name, cuisine for a cuisine. Closed restaurants are hidden "
        "unless include_closed is true and cannot take orders."))
    async def search_restaurants(
        ctx: Context,
        query: Annotated[str | None, Field(description="Restaurant name words, e.g. 'Spice House'")] = None,
        cuisine: Annotated[str | None, Field(description="South Indian, North Indian, Chinese, Biryani, Street Food, Healthy, Seafood, Desserts")] = None,
        dish_query: Annotated[str | None, Field(description="Words that must appear in the dish name")] = None,
        max_price: Annotated[int | None, Field(ge=1, description="Maximum price of a single dish in rupees")] = None,
        min_rating: Annotated[float | None, Field(ge=0, le=5)] = None,
        max_eta_minutes: Annotated[int | None, Field(ge=1, description="Delivery ETA limit in minutes")] = None,
        min_spice: Annotated[int | None, Field(ge=1, le=5, description="Spicy means 4 or more")] = None,
        max_spice: Annotated[int | None, Field(ge=1, le=5)] = None,
        veg_only: bool = False,
        include_closed: bool = False,
        city: Annotated[str | None, Field(description="Defaults to the user's city")] = None,
        limit: Annotated[int, Field(ge=1, le=25)] = 8,
    ) -> s.SearchResult:
        data = await call(ctx, "GET", "/api/restaurants/search", params=dict(
            query=query, cuisine=cuisine, dish_query=dish_query, max_price=max_price, min_rating=min_rating,
            max_eta_minutes=max_eta_minutes, min_spice=min_spice, max_spice=max_spice, veg_only=veg_only,
            include_closed=include_closed, city=city, limit=limit))
        return s.SearchResult.model_validate(data)

    @mcp.tool(name="get_menu", annotations=READ, description=(
        "Full menu of one restaurant (ids like R001). Every dish has safe_for_you; never add a dish where it is "
        "false. Set safe_only to hide unsafe dishes."))
    async def get_menu(ctx: Context, restaurant_id: Annotated[str, Field(description="e.g. R001")],
                       safe_only: bool = False) -> s.MenuResult:
        data = await call(ctx, "GET", f"/api/restaurants/{restaurant_id}/menu", params={"safe_only": safe_only})
        return s.MenuResult.model_validate(data)

    @mcp.tool(name="add_to_cart", annotations=WRITE, description=(
        "Add a dish (ids like D0001) to the user's cart. Rejected by the server if it contains one of the "
        "user's allergens, breaks their diet, or the restaurant is closed. A cart holds one restaurant; if "
        "the user wants another, ask them, then retry with replace_cart=true. mode='add' adds quantity; "
        "mode='set' sets the exact quantity (use it for 'make it two'; quantity 0 removes the dish)."))
    async def add_to_cart(ctx: Context, dish_id: Annotated[str, Field(description="e.g. D0001")],
                          quantity: Annotated[int, Field(ge=0, le=20)] = 1,
                          mode: Literal["add", "set"] = "add", replace_cart: bool = False) -> s.Cart:
        data = await call(ctx, "POST", "/api/cart/items", body=dict(
            dish_id=dish_id, quantity=quantity, mode=mode, replace_cart=replace_cart))
        return s.Cart.model_validate(data)

    @mcp.tool(name="view_cart", annotations=READ, description="Show the user's current cart, totals and ETA.")
    async def view_cart(ctx: Context) -> s.Cart:
        return s.Cart.model_validate(await call(ctx, "GET", "/api/cart"))

    @mcp.tool(name="preview_order", annotations=WRITE, description=(
        "Validate the cart and return the order summary with a one-time confirmation_id. This does NOT place "
        "the order. Show the summary to the user and wait for an explicit yes. Any cart change invalidates "
        "the id, and it expires after a few minutes."))
    async def preview_order(ctx: Context) -> s.Preview:
        return s.Preview.model_validate(await call(ctx, "POST", "/api/orders/preview"))

    @mcp.tool(name="place_order", annotations=DESTRUCTIVE, description=(
        "Place the order. Requires the confirmation_id from preview_order, which is checked by the server: it "
        "must belong to this user, be unexpired, unused and match the current cart. Only call this after the "
        "user explicitly said yes to the preview. If the server answers acknowledgement_required (over budget or "
        "above ₹2,000), ask the user again and retry with acknowledge=true only after they agree."))
    async def place_order(ctx: Context, confirmation_id: str, acknowledge: bool = False) -> s.Order:
        data = await call(ctx, "POST", "/api/orders", body=dict(confirmation_id=confirmation_id,
                                                              acknowledge=acknowledge))
        return s.Order.model_validate(data)

    @mcp.tool(name="track_order", annotations=READ, description=(
        "Current status and timeline of an order (PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED, "
        "CANCELLED). Omit order_id to track the latest active order."))
    async def track_order(ctx: Context, order_id: str | None = None) -> s.Order:
        path = f"/api/orders/{order_id}" if order_id else "/api/orders/active"
        data = await call(ctx, "GET", path)
        if not order_id:
            data = data.get("order")
            if not data:
                from mcp.server.fastmcp.exceptions import ToolError
                import json
                raise ToolError(json.dumps({"error_code": "order_not_found", "message": "You have no active order."}))
        return s.Order.model_validate(data)

    @mcp.tool(name="cancel_order", annotations=DESTRUCTIVE, description=(
        "Cancel an order. Only possible while it is PLACED or ACCEPTED; later it is rejected. Ask the user to "
        "confirm before cancelling."))
    async def cancel_order(ctx: Context, order_id: str) -> s.Order:
        return s.Order.model_validate(await call(ctx, "POST", f"/api/orders/{order_id}/cancel"))

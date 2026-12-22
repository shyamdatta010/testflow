"""Controlled demonstration target application owned by TestFlow.

Used strictly for testing and viva demonstrations of ApiTestExecutor and
PlaywrightWebExecutor without relying on unstable external websites.
"""

from __future__ import annotations

import asyncio
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

demo_app = FastAPI(title="TestFlow Demo Target App")


@demo_app.get("/health")
async def demo_health() -> dict[str, str]:
    return {"status": "healthy", "service": "demo-shop"}


@demo_app.get("/api/items")
async def demo_items() -> dict[str, object]:
    return {"items": [{"id": 1, "name": "Widget"}, {"id": 2, "name": "Gadget"}], "count": 2}


@demo_app.get("/api/slow")
async def demo_slow() -> dict[str, str]:
    await asyncio.sleep(3.0)
    return {"status": "slow-complete"}


@demo_app.get("/login", response_class=HTMLResponse)
async def demo_login_page() -> str:
    return """<!doctype html>
<html>
  <head><title>Demo Shop Login</title></head>
  <body>
    <h1>Demo Shop Sign In</h1>
    <form method="post" action="/login">
      <input name="email" type="email" placeholder="Email" />
      <input name="password" type="password" placeholder="Password" />
      <button type="submit">Sign In</button>
    </form>
  </body>
</html>"""


@demo_app.post("/login", response_class=HTMLResponse)
async def demo_login_submit(request: Request) -> HTMLResponse:
    raw = (await request.body()).decode("utf-8")
    parsed = parse_qs(raw)
    email = parsed.get("email", [""])[0]
    password = parsed.get("password", [""])[0]
    if email == "demo@testflow.org" and password == "DemoPass1":
        return HTMLResponse(
            "<html><head><title>Welcome</title></head>"
            "<body><h1 id='welcome'>Welcome Demo Tester</h1></body></html>"
        )
    return HTMLResponse(
        "<html><head><title>Demo Shop Login</title></head>"
        "<body><p id='error'>Invalid demo credentials</p></body></html>",
        status_code=401,
    )


@demo_app.get("/api/fail")
async def demo_fail() -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": "simulated failure"})


@demo_app.post("/api/items")
async def demo_create_item(request: Request) -> JSONResponse:
    body = await request.json()
    return JSONResponse(status_code=201, content={"created": True, "item": body})


@demo_app.put("/api/items/{item_id}")
async def demo_update_item(item_id: int, request: Request) -> dict[str, object]:
    body = await request.json()
    return {"updated": True, "id": item_id, "item": body}


@demo_app.patch("/api/items/{item_id}")
async def demo_patch_item(item_id: int, request: Request) -> dict[str, object]:
    body = await request.json()
    return {"patched": True, "id": item_id, "changes": body}


@demo_app.delete("/api/items/{item_id}")
async def demo_delete_item(item_id: int) -> dict[str, object]:
    return {"deleted": True, "id": item_id}


@demo_app.get("/api/secure-bearer")
async def demo_secure_bearer(request: Request) -> JSONResponse:
    auth = request.headers.get("authorization", "")
    if auth != "Bearer demo-secret-token":
        return JSONResponse(status_code=401, content={"error": "unauthorized"})
    return JSONResponse(status_code=200, content={"authenticated": True, "scheme": "bearer"})


@demo_app.get("/api/secure-apikey")
async def demo_secure_apikey(request: Request) -> JSONResponse:
    api_key = request.headers.get("x-api-key", "")
    if api_key != "demo-key-123":
        return JSONResponse(status_code=403, content={"error": "invalid_api_key"})
    return JSONResponse(status_code=200, content={"authenticated": True, "scheme": "api_key"})


@demo_app.get("/api/large")
async def demo_large_response() -> JSONResponse:
    return JSONResponse(status_code=200, content={"blob": "x" * (1200 * 1024)})


@demo_app.get("/playground", response_class=HTMLResponse)
async def demo_playground_page() -> str:
    """Controlled sample web app exercising every low-code Playwright action."""
    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Demo Shop Playground</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        max-width: 560px;
        margin: 2rem auto;
        padding: 1rem;
      }
      label { display: block; margin-top: 0.75rem; font-weight: 600; font-size: 0.9rem; }
      input[type="text"], select { width: 100%; padding: 0.5rem; margin-top: 0.25rem; }
      .row { display: flex; align-items: center; gap: 0.5rem; margin-top: 0.9rem; }
      button { margin-top: 1rem; padding: 0.55rem 1.1rem; cursor: pointer; }
      #order-status {
        display: none;
        margin-top: 1rem;
        padding: 0.75rem;
        border: 1px solid #2e7d32;
        background: #e8f5e9;
        color: #1b5e20;
      }
      #summary-link-wrap { margin-top: 1rem; }
    </style>
  </head>
  <body>
    <h1 id="playground-title">Demo Shop Order Form</h1>
    <form id="order-form">
      <label for="customer-name">Customer Name</label>
      <input id="customer-name" name="customerName" type="text" placeholder="Enter customer name" />

      <label for="shipping-method">Shipping Method</label>
      <select id="shipping-method" name="shipping">
        <option value="standard">Standard (3-5 days)</option>
        <option value="express">Express (1-2 days)</option>
        <option value="overnight">Overnight</option>
      </select>

      <div class="row">
        <input id="accept-terms" name="acceptTerms" type="checkbox" />
        <label for="accept-terms" style="margin-top:0;">Accept terms and conditions</label>
      </div>

      <button id="place-order" type="submit">Place Order</button>
    </form>

    <div id="order-status" role="status"></div>
    <p id="summary-link-wrap">
      <a id="nav-summary" href="/playground/summary">View Order Summary</a>
    </p>

    <script>
      const form = document.getElementById("order-form");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const name = document.getElementById("customer-name").value.trim() || "Guest";
        const shipping = document.getElementById("shipping-method").value;
        const accepted = document.getElementById("accept-terms").checked;
        const status = document.getElementById("order-status");
        status.style.display = "none";
        setTimeout(() => {
          if (!accepted) {
            status.textContent = "Please accept the terms before placing your order.";
          } else {
            status.textContent = `Order confirmed for ${name} via ${shipping} shipping`;
          }
          status.style.display = "block";
        }, 200);
      });
    </script>
  </body>
</html>"""


@demo_app.get("/playground/summary", response_class=HTMLResponse)
async def demo_playground_summary() -> str:
    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Demo Shop Order Summary</title>
  </head>
  <body>
    <h1 id="summary-heading">Order Summary</h1>
    <p id="summary-detail">Your controlled demo order is complete.</p>
    <a id="back-playground" href="/playground">Back to Playground</a>
  </body>
</html>"""

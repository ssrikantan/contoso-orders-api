"""
Contoso Orders API
==================
Order management service for the Contoso e-commerce platform.
Handles order creation, status tracking, and fulfillment.
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum
import uuid

import structlog

from app.logging_config import configure_logging
from app.middleware import RequestContextMiddleware

configure_logging()
logger = structlog.get_logger()

app = FastAPI(
    title="Contoso Orders API",
    description="Order management service for Contoso e-commerce",
    version="1.0.0",
)

app.add_middleware(RequestContextMiddleware)

# =============================================================================
# MODELS
# =============================================================================

class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"

class OrderItem(BaseModel):
    product_id: str
    sku: str
    name: str
    quantity: int = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)
    
    @property
    def total_price(self) -> float:
        return self.quantity * self.unit_price

class ShippingAddress(BaseModel):
    street: str
    city: str
    state: str
    postal_code: str
    country: str = "US"

class Order(BaseModel):
    id: str = Field(default_factory=lambda: f"ORD-{uuid.uuid4().hex[:8].upper()}")
    customer_id: str
    items: List[OrderItem]
    shipping_address: ShippingAddress
    status: OrderStatus = OrderStatus.PENDING
    subtotal: float = 0.0
    tax: float = 0.0
    shipping_cost: float = 0.0
    total: float = 0.0
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    shipped_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None

class OrderCreate(BaseModel):
    customer_id: str
    items: List[OrderItem]
    shipping_address: ShippingAddress
    notes: Optional[str] = None

class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    notes: Optional[str] = None

# =============================================================================
# IN-MEMORY DATABASE (for demo purposes)
# =============================================================================

orders_db: dict[str, Order] = {}

# Tax rate for demo
TAX_RATE = 0.08
SHIPPING_RATE = 5.99

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def calculate_order_totals(items: List[OrderItem]) -> tuple[float, float, float, float]:
    """Calculate order totals."""
    subtotal = sum(item.quantity * item.unit_price for item in items)
    tax = subtotal * TAX_RATE
    shipping = SHIPPING_RATE if subtotal < 100 else 0.0  # Free shipping over $100
    total = subtotal + tax + shipping
    return subtotal, tax, shipping, total

def process_order_async(order_id: str):
    """Background task to process order."""
    logger.info("processing_order_background", order_id=order_id)

# =============================================================================
# HEALTH ENDPOINTS
# =============================================================================

@app.get("/healthz")
def healthz():
    """Liveness probe - checks if the process is alive."""
    return {
        "status": "healthy",
        "service": "contoso-orders-api",
        "version": "1.0.0",
    }


@app.get("/readyz")
def readyz():
    """Readiness probe - checks if the service is ready to accept traffic."""
    return {
        "status": "ready",
        "service": "contoso-orders-api",
        "version": "1.0.0",
    }

# =============================================================================
# ENDPOINTS
# =============================================================================

@app.get("/")
def root():
    """Root endpoint returning service info."""
    return {
        "service": "contoso-orders-api",
        "message": "Welcome to Contoso Orders API",
        "version": "1.0.0",
    }


@app.get("/orders", response_model=List[Order])
def list_orders(
    customer_id: Optional[str] = None,
    status: Optional[OrderStatus] = None,
    limit: int = 50,
):
    """List orders with optional filtering."""
    logger.info("listing_orders", customer_id=customer_id, status=status)
    
    orders = list(orders_db.values())
    
    if customer_id:
        orders = [o for o in orders if o.customer_id == customer_id]
    
    if status:
        orders = [o for o in orders if o.status == status]
    
    # Sort by created_at descending
    orders.sort(key=lambda o: o.created_at, reverse=True)
    
    return orders[:limit]


@app.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order by ID."""
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    return orders_db[order_id]


@app.post("/orders", response_model=Order, status_code=201)
def create_order(
    order_data: OrderCreate,
    background_tasks: BackgroundTasks,
):
    """Create a new order."""
    logger.info("creating_order", customer_id=order_data.customer_id)
    
    if not order_data.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")
    
    # Calculate totals
    subtotal, tax, shipping, total = calculate_order_totals(order_data.items)
    
    # Create order
    order = Order(
        customer_id=order_data.customer_id,
        items=order_data.items,
        shipping_address=order_data.shipping_address,
        notes=order_data.notes,
        subtotal=round(subtotal, 2),
        tax=round(tax, 2),
        shipping_cost=round(shipping, 2),
        total=round(total, 2),
    )
    
    orders_db[order.id] = order
    
    # Queue background processing
    background_tasks.add_task(process_order_async, order.id)
    logger.info("order_created", order_id=order.id, total=order.total)
    return order


@app.patch("/orders/{order_id}/status", response_model=Order)
def update_order_status(order_id: str, status_update: OrderStatusUpdate):
    """Update order status."""
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order = orders_db[order_id]
    old_status = order.status
    
    # Validate status transition
    valid_transitions = {
        OrderStatus.PENDING: [OrderStatus.CONFIRMED, OrderStatus.CANCELLED],
        OrderStatus.CONFIRMED: [OrderStatus.PROCESSING, OrderStatus.CANCELLED],
        OrderStatus.PROCESSING: [OrderStatus.SHIPPED, OrderStatus.CANCELLED],
        OrderStatus.SHIPPED: [OrderStatus.DELIVERED],
        OrderStatus.DELIVERED: [OrderStatus.REFUNDED],
        OrderStatus.CANCELLED: [],
        OrderStatus.REFUNDED: [],
    }
    
    if status_update.status not in valid_transitions.get(order.status, []):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status transition from {order.status} to {status_update.status}"
        )
    
    # Update status
    order.status = status_update.status
    order.updated_at = datetime.utcnow()
    
    if status_update.notes:
        order.notes = (order.notes or "") + f"\n[{datetime.utcnow().isoformat()}] {status_update.notes}"
    
    if status_update.status == OrderStatus.SHIPPED:
        order.shipped_at = datetime.utcnow()
    elif status_update.status == OrderStatus.DELIVERED:
        order.delivered_at = datetime.utcnow()
    logger.info("order_status_changed", order_id=order_id, old_status=old_status, new_status=status_update.status)
    return order


@app.post("/orders/{order_id}/cancel", response_model=Order)
def cancel_order(order_id: str):
    """Cancel an order."""
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order = orders_db[order_id]
    
    if order.status not in [OrderStatus.PENDING, OrderStatus.CONFIRMED, OrderStatus.PROCESSING]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order in {order.status} status"
        )
    
    order.status = OrderStatus.CANCELLED
    order.updated_at = datetime.utcnow()
    logger.info("order_cancelled", order_id=order_id)
    return order


@app.get("/orders/{order_id}/tracking")
def get_order_tracking(order_id: str):
    """Get tracking information for an order."""
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order = orders_db[order_id]
    
    timeline = [
        {"status": "created", "timestamp": order.created_at.isoformat(), "message": "Order placed"}
    ]
    
    if order.status in [OrderStatus.CONFIRMED, OrderStatus.PROCESSING, OrderStatus.SHIPPED, OrderStatus.DELIVERED]:
        timeline.append({"status": "confirmed", "timestamp": order.updated_at.isoformat(), "message": "Order confirmed"})
    
    if order.shipped_at:
        timeline.append({"status": "shipped", "timestamp": order.shipped_at.isoformat(), "message": "Order shipped"})
    
    if order.delivered_at:
        timeline.append({"status": "delivered", "timestamp": order.delivered_at.isoformat(), "message": "Order delivered"})
    
    return {
        "order_id": order_id,
        "current_status": order.status,
        "timeline": timeline,
    }

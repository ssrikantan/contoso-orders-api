# contoso-orders-api

Order management service for Contoso e-commerce platform.

## Running

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## API

- `GET /` - Service info
- `GET /orders` - List orders
- `POST /orders` - Create order
- `PATCH /orders/{id}/status` - Update order status

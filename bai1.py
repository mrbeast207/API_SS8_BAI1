from fastapi import FastAPI, HTTPException, status
from typing import Optional
from datetime import date
from pydantic import BaseModel, Field
app = FastAPI()

class CarrierBase(BaseModel):
    code: str = Field(..., description="Mã đối tác (Unique)")
    name: str = Field(..., description="Tên đối tác vận chuyển")
    max_weight_capacity: int = Field(..., description="Tải trọng tối đa (kg)", gt=0)
    status: str = Field("ACTIVE", description="Trạng thái: ACTIVE, SUSPENDED, INACTIVE")

class CarrierCreate(CarrierBase):
    pass

class CarrierUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    max_weight_capacity: Optional[int] = Field(None, gt=0)
    status: Optional[str] = None

class CarrierResponse(CarrierBase):
    id: int

    class Config:
        from_attributes = True

class ShipmentCreate(BaseModel):
    carrier_id: int = Field(..., description="ID của đối tác vận chuyển")
    order_reference: str = Field(..., description="Mã tham chiếu đơn hàng")
    total_weight: int = Field(..., description="Tổng khối lượng hàng hóa (kg)", gt=0)
    dispatch_date: date = Field(..., description="Ngày điều phối")
    shift: str = Field(..., description="Ca điều phối: MORNING, AFTERNOON, EVENING")

class ShipmentResponse(ShipmentCreate):
    id: int

    class Config:
        from_attributes = True
carriers_db = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments_db = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": date(2026, 7, 1),
        "shift": "MORNING"
    }
]

carrier_id_counter = 4
shipment_id_counter = 2

@app.post("/carriers", response_model=CarrierResponse, status_code=status.HTTP_201_CREATED, tags=["Carriers"])
def create_carrier(carrier_in: CarrierCreate):
    global carrier_id_counter
    for c in carriers_db:
        if c["code"].upper() == carrier_in.code.upper():
            raise HTTPException(status_code=400, detail=f"Carrier code '{carrier_in.code}' already exists.")
    
    new_carrier = carrier_in.dict()
    new_carrier["id"] = carrier_id_counter
    carriers_db.append(new_carrier)
    
    carrier_id_counter += 1
    return new_carrier


@app.get("/carriers", response_model=list[CarrierResponse], tags=["Carriers"])
def get_carriers(
    keyword: Optional[str] = None,
    status: Optional[str] = None,
    min_weight: Optional[int] = None
):
    filtered_carriers = carriers_db
    if keyword:
        kw = keyword.lower()
        filtered_carriers = [
            c for c in filtered_carriers 
            if kw in c["name"].lower() or kw in c["code"].lower()
        ]
        
    if status:
        filtered_carriers = [c for c in filtered_carriers if c["status"].upper() == status.upper()]
        
    if min_weight is not None:
        filtered_carriers = [c for c in filtered_carriers if c["max_weight_capacity"] >= min_weight]
        
    return filtered_carriers


@app.get("/carriers/{carrier_id}", response_model=CarrierResponse, tags=["Carriers"])
def get_carrier_by_id(carrier_id: int):
    for c in carriers_db:
        if c["id"] == carrier_id:
            return c
    raise HTTPException(status_code=404, detail="Carrier not found")


@app.put("/carriers/{carrier_id}", response_model=CarrierResponse, tags=["Carriers"])
def update_carrier(carrier_id: int, carrier_in: CarrierUpdate):
    for c in carriers_db:
        if c["id"] == carrier_id:
            update_data = carrier_in.dict(exclude_unset=True)
            for key, value in update_data.items():
                c[key] = value
            return c
            
    raise HTTPException(status_code=404, detail="Carrier not found")


@app.delete("/carriers/{carrier_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Carriers"])
def delete_carrier(carrier_id: int):
    global carriers_db
    for idx, c in enumerate(carriers_db):
        if c["id"] == carrier_id:
            carriers_db.pop(idx)
            return
            
    raise HTTPException(status_code=404, detail="Carrier not found")

@app.post("/shipments", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED, tags=["Shipments"])
def create_shipment(shipment_in: ShipmentCreate):
    global shipment_id_counter
    
    target_carrier = None
    for c in carriers_db:
        if c["id"] == shipment_in.carrier_id:
            target_carrier = c
            break
            
    if not target_carrier:
        raise HTTPException(status_code=400, detail="Carrier ID does not exist.")
        
    if target_carrier["status"].upper() != "ACTIVE":
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot assign shipment. Carrier status is currently {target_carrier['status']}."
        )
        
    if shipment_in.total_weight > target_carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=400,
            detail=f"Total weight ({shipment_in.total_weight}) exceeds partner's maximum capacity ({target_carrier['max_weight_capacity']})."
        )

    for s in shipments_db:
        if (
            s["carrier_id"] == shipment_in.carrier_id and
            s["dispatch_date"] == shipment_in.dispatch_date and
            s["shift"].upper() == shipment_in.shift.upper()
        ):
            raise HTTPException(
                status_code=400,
                detail=f"This partner is already scheduled for shift '{shipment_in.shift}' on date '{shipment_in.dispatch_date}'."
            )
            
    new_shipment = shipment_in.dict()
    new_shipment["id"] = shipment_id_counter
    shipments_db.append(new_shipment)
    
    shipment_id_counter += 1
    return new_shipment

@app.get("/shipments", response_model=list[ShipmentResponse], tags=["Shipments"])
def get_all_shipments():
    return shipments_db
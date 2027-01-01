import os, csv, io
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import Base, engine, get_db
from .models import User, ProductionLine, Product, SKU, SampleEntry, AuditLog
from .schemas import LoginIn, UserCreate, PasswordChange, LineIn, ProductIn, SKUIn, SampleIn, UserActiveIn
from .security import hash_password, verify_password, make_token, read_token

app = FastAPI(title="CSMS API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS","*").split(","),
                   allow_credentials=False, allow_methods=["GET","POST","PUT","DELETE"],
                   allow_headers=["Authorization","Content-Type"])
Base.metadata.create_all(bind=engine)
bearer = HTTPBearer(auto_error=False)

def audit(db, user, action, details=""):
    db.add(AuditLog(user_id=user.id if user else None, action=action, details=details))
    db.commit()

def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not creds:
        raise HTTPException(401, "Authentication required")
    payload = read_token(creds.credentials)
    if not payload:
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "User inactive or not found")
    return user

def admin(user=Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Admin permission required")
    return user

@app.get("/")
def home():
    return {"application":"CSMS","status":"running"}

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"status":"healthy","database":"connected","time":datetime.now(timezone.utc).isoformat()}

@app.post("/setup/first-admin")
def first_admin(payload: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).count():
        raise HTTPException(409, "Initial admin already exists")
    if payload.role != "admin":
        raise HTTPException(400, "First account must be admin")
    user=User(employee_id=payload.employee_id, full_name=payload.full_name,
              password_hash=hash_password(payload.temporary_password), role="admin", must_change_password=True)
    db.add(user); db.commit(); db.refresh(user)
    return {"message":"Initial admin created","employee_id":user.employee_id}

@app.post("/auth/login")
def login(payload: LoginIn, db: Session=Depends(get_db)):
    user=db.query(User).filter_by(employee_id=payload.employee_id).first()
    if not user or not verify_password(payload.password,user.password_hash):
        raise HTTPException(401,"Invalid employee ID or password")
    if not user.is_active: raise HTTPException(403,"Account inactive")
    return {"access_token":make_token(user),"token_type":"bearer",
            "user":{"id":user.id,"employee_id":user.employee_id,"full_name":user.full_name,
                    "role":user.role,"must_change_password":user.must_change_password}}

@app.get("/auth/me")
def me(user=Depends(current_user)):
    return {"id":user.id,"employee_id":user.employee_id,"full_name":user.full_name,
            "role":user.role,"must_change_password":user.must_change_password}

@app.post("/auth/change-password")
def change_password(payload: PasswordChange, db: Session=Depends(get_db), user=Depends(current_user)):
    if not verify_password(payload.current_password,user.password_hash):
        raise HTTPException(400,"Current password is incorrect")
    user.password_hash=hash_password(payload.new_password); user.must_change_password=False
    db.commit(); audit(db,user,"PASSWORD_CHANGED","User changed password")
    return {"message":"Password changed"}

@app.post("/admin/users")
def create_user(payload: UserCreate, db: Session=Depends(get_db), user=Depends(admin)):
    if payload.role not in ("employee","admin"): raise HTTPException(400,"Invalid role")
    if db.query(User).filter_by(employee_id=payload.employee_id).first(): raise HTTPException(409,"Employee ID already exists")
    obj=User(employee_id=payload.employee_id,full_name=payload.full_name,
             password_hash=hash_password(payload.temporary_password),role=payload.role)
    db.add(obj); db.commit(); db.refresh(obj); audit(db,user,"USER_CREATED",payload.employee_id)
    return {"id":obj.id,"employee_id":obj.employee_id,"role":obj.role}

@app.get("/admin/users")
def users(db: Session=Depends(get_db), user=Depends(admin)):
    return [{"id":u.id,"employee_id":u.employee_id,"full_name":u.full_name,"role":u.role,
             "is_active":u.is_active,"must_change_password":u.must_change_password}
            for u in db.query(User).order_by(User.employee_id).all()]

@app.put("/admin/users/{uid}/status")
def user_status(uid:int,payload:UserActiveIn,db:Session=Depends(get_db),user=Depends(admin)):
    obj=db.get(User,uid)
    if not obj: raise HTTPException(404,"User not found")
    obj.is_active=payload.is_active; db.commit(); audit(db,user,"USER_STATUS_CHANGED",f"{obj.employee_id}:{payload.is_active}")
    return {"message":"User status updated"}

@app.post("/master/lines")
def add_line(payload:LineIn,db:Session=Depends(get_db),user=Depends(admin)):
    if db.query(ProductionLine).filter_by(name=payload.name.strip()).first(): raise HTTPException(409,"Line exists")
    obj=ProductionLine(name=payload.name.strip()); db.add(obj); db.commit(); db.refresh(obj)
    audit(db,user,"LINE_CREATED",obj.name); return {"id":obj.id,"name":obj.name}

@app.get("/master/lines")
def lines(db:Session=Depends(get_db),user=Depends(current_user)):
    return [{"id":x.id,"name":x.name} for x in db.query(ProductionLine).filter_by(is_active=True).all()]

@app.post("/master/products")
def add_product(payload:ProductIn,db:Session=Depends(get_db),user=Depends(admin)):
    if not db.get(ProductionLine,payload.line_id): raise HTTPException(404,"Line not found")
    obj=Product(line_id=payload.line_id,name=payload.name.strip()); db.add(obj); db.commit(); db.refresh(obj)
    audit(db,user,"PRODUCT_CREATED",obj.name); return {"id":obj.id,"name":obj.name}

@app.get("/master/products/{line_id}")
def products(line_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    return [{"id":x.id,"name":x.name} for x in db.query(Product).filter_by(line_id=line_id,is_active=True).all()]

@app.post("/master/skus")
def add_sku(payload:SKUIn,db:Session=Depends(get_db),user=Depends(admin)):
    if not db.get(Product,payload.product_id): raise HTTPException(404,"Product not found")
    obj=SKU(product_id=payload.product_id,name=payload.name.strip()); db.add(obj); db.commit(); db.refresh(obj)
    audit(db,user,"SKU_CREATED",obj.name); return {"id":obj.id,"name":obj.name}

@app.get("/master/skus/{product_id}")
def skus(product_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    return [{"id":x.id,"name":x.name} for x in db.query(SKU).filter_by(product_id=product_id,is_active=True).all()]

@app.post("/samples")
def create_sample(payload:SampleIn,db:Session=Depends(get_db),user=Depends(current_user)):
    if not db.get(ProductionLine,payload.line_id): raise HTTPException(400,"Invalid line")
    prod=db.get(Product,payload.product_id); sku=db.get(SKU,payload.sku_id)
    if not prod or prod.line_id!=payload.line_id or not sku or sku.product_id!=prod.id:
        raise HTTPException(400,"Line, product and SKU do not match")
    obj=SampleEntry(employee_id=user.id,**payload.model_dump()); db.add(obj); db.commit(); db.refresh(obj)
    return {"id":obj.id,"message":"Sample saved","created_at":obj.created_at.isoformat()}

@app.get("/samples")
def samples(db:Session=Depends(get_db),user=Depends(current_user)):
    q=db.query(SampleEntry)
    if user.role!="admin": q=q.filter(SampleEntry.employee_id==user.id)
    rows=q.order_by(SampleEntry.created_at.desc()).all()
    return [{"id":x.id,"employee_id":db.get(User,x.employee_id).employee_id,
             "employee_name":db.get(User,x.employee_id).full_name,
             "line":db.get(ProductionLine,x.line_id).name,"product":db.get(Product,x.product_id).name,
             "sku":db.get(SKU,x.sku_id).name,"batch_number":x.batch_number,
             "quantity":x.quantity,"unit":x.unit,"remarks":x.remarks,
             "created_at":x.created_at.isoformat()} for x in rows]

@app.delete("/admin/samples/{sid}")
def delete_sample(sid:int,db:Session=Depends(get_db),user=Depends(admin)):
    obj=db.get(SampleEntry,sid)
    if not obj: raise HTTPException(404,"Sample not found")
    db.delete(obj); db.commit(); audit(db,user,"SAMPLE_DELETED",f"sample_id={sid}")
    return {"message":"Sample deleted"}

@app.get("/admin/audit")
def audit_logs(db:Session=Depends(get_db),user=Depends(admin)):
    return [{"id":x.id,"action":x.action,"details":x.details,"created_at":x.created_at.isoformat(),
             "user":db.get(User,x.user_id).employee_id if x.user_id and db.get(User,x.user_id) else None}
            for x in db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(500).all()]

@app.get("/samples/export.csv")
def export_samples(db:Session=Depends(get_db),user=Depends(current_user)):
    q=db.query(SampleEntry)
    if user.role!="admin": q=q.filter(SampleEntry.employee_id==user.id)
    out=io.StringIO(); w=csv.writer(out)
    w.writerow(["ID","Employee ID","Employee Name","Line","Product","SKU","Batch","Quantity","Unit","Remarks","Timestamp UTC"])
    for x in q.order_by(SampleEntry.created_at.desc()).all():
        u=db.get(User,x.employee_id)
        w.writerow([x.id,u.employee_id,u.full_name,db.get(ProductionLine,x.line_id).name,
                    db.get(Product,x.product_id).name,db.get(SKU,x.sku_id).name,x.batch_number,
                    x.quantity,x.unit,x.remarks or "",x.created_at.isoformat()])
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",
        headers={"Content-Disposition":"attachment; filename=csms-samples.csv"})

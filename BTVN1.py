from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel
from datetime import datetime

# --- CẤU HÌNH DATABASE ---
engine = create_engine("mysql+pymysql://user:password@localhost/workshop_db")
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- MODELS ---
class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    student_code = Column(String(50), unique=True)
    full_name = Column(String(255))
    status = Column(String(50), default="ACTIVE")

class Workshop(Base):
    __tablename__ = "workshops"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255))
    maximum_participants = Column(Integer)
    start_time = Column(DateTime)
    status = Column(String(50), default="OPEN")

class Registration(Base):
    __tablename__ = "registrations"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    workshop_id = Column(Integer, ForeignKey("workshops.id"))
    status = Column(String(50), default="REGISTERED") # REGISTERED hoặc CANCELLED

# --- SCHEMA ---
class RegisterRequest(BaseModel):
    student_id: int
    workshop_id: int

app = FastAPI()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- API ĐĂNG KÝ WORKSHOP ---
@app.post("/registrations")
def register_workshop(req: RegisterRequest, db: Session = Depends(get_db)):
    # 1. Kiểm tra sinh viên
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Sinh viên không tồn tại.")
    if student.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Sinh viên không ở trạng thái ACTIVE.")

    # 2. Kiểm tra workshop
    workshop = db.query(Workshop).filter(Workshop.id == req.workshop_id).first()
    if not workshop:
        raise HTTPException(status_code=404, detail="Workshop không tồn tại.")
    if workshop.status != "OPEN" or workshop.start_time <= datetime.now():
        raise HTTPException(status_code=400, detail="Workshop đã đóng hoặc đã bắt đầu.")

    # 3. Kiểm tra đăng ký trùng (chỉ xét các đăng ký đang REGISTERED)
    existing_reg = db.query(Registration).filter(
        Registration.student_id == req.student_id,
        Registration.workshop_id == req.workshop_id,
        Registration.status == "REGISTERED"
    ).first()
    if existing_reg:
        raise HTTPException(status_code=400, detail="Sinh viên đã đăng ký workshop này rồi.")

    # 4. Kiểm tra giới hạn số người
    current_participants = db.query(Registration).filter(
        Registration.workshop_id == req.workshop_id,
        Registration.status == "REGISTERED"
    ).count()
    if current_participants >= workshop.maximum_participants:
        raise HTTPException(status_code=400, detail="Workshop đã đủ số lượng người tham gia.")

    # 5. Thực hiện đăng ký
    new_registration = Registration(
        student_id=req.student_id,
        workshop_id=req.workshop_id,
        status="REGISTERED"
    )
    db.add(new_registration)
    db.commit()
    db.refresh(new_registration)
    
    return {"message": "Đăng ký thành công", "registration_id": new_registration.id}

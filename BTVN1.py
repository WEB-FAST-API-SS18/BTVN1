from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship, Session
from datetime import datetime
from pydantic import BaseModel

# --- 1. SQLALCHEMY MODELS ---

class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    student_code = Column(String(20), unique=True, index=True)
    full_name = Column(String(100))
    email = Column(String(100), unique=True)
    status = Column(String(20), default="ACTIVE") # ACTIVE, INACTIVE

    registrations = relationship("Registration", back_populates="student")

class Workshop(Base):
    __tablename__ = "workshops"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200))
    maximum_participants = Column(Integer)
    status = Column(String(20), default="OPEN") # OPEN, CLOSED
    
    registrations = relationship("Registration", back_populates="workshop")

class Registration(Base):
    __tablename__ = "registrations"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    workshop_id = Column(Integer, ForeignKey("workshops.id"))
    registered_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="REGISTERED") # REGISTERED, CANCELLED

    student = relationship("Student", back_populates="registrations")
    workshop = relationship("Workshop", back_populates="registrations")

# --- 2. PYDANTIC SCHEMAS ---

class RegistrationCreate(BaseModel):
    student_id: int
    workshop_id: int

# --- 3. API ĐĂNG KÝ WORKSHOP (CORE LOGIC) ---

@app.post("/registrations", status_code=status.HTTP_201_CREATED)
def register_workshop(req: RegistrationCreate, db: Session = Depends(get_db)):
    
    # 1. Kiểm tra sinh viên tồn tại và ACTIVE (Yêu cầu 9 & Nghiệp vụ)
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Sinh viên không tồn tại")
    if student.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Sinh viên không đủ điều kiện đăng ký")

    # 2. Kiểm tra workshop tồn tại (Yêu cầu 10)
    workshop = db.query(Workshop).filter(Workshop.id == req.workshop_id).first()
    if not workshop:
        raise HTTPException(status_code=404, detail="Workshop không tồn tại")

    # 3. Kiểm tra trạng thái workshop (Yêu cầu 7)
    if workshop.status != "OPEN":
        raise HTTPException(status_code=400, detail="Workshop đã đóng đăng ký")

    # 4. Kiểm tra đăng ký trùng (Yêu cầu 6)
    existing_reg = db.query(Registration).filter(
        Registration.student_id == req.student_id,
        Registration.workshop_id == req.workshop_id,
        Registration.status == "REGISTERED"
    ).first()
    if existing_reg:
        raise HTTPException(status_code=400, detail="Bạn đã đăng ký workshop này rồi")

    # 5. Kiểm tra giới hạn số lượng người (Yêu cầu 8)
    current_participants = db.query(func.count(Registration.id)).filter(
        Registration.workshop_id == req.workshop_id,
        Registration.status == "REGISTERED"
    ).scalar()
    
    if current_participants >= workshop.maximum_participants:
        # Auto đổi trạng thái workshop thành CLOSED nếu vừa đủ người
        workshop.status = "CLOSED"
        db.commit()
        raise HTTPException(status_code=400, detail="Workshop đã đủ số lượng người tham gia")

    # 6. Hợp lệ -> Tạo đăng ký mới
    new_registration = Registration(
        student_id=req.student_id,
        workshop_id=req.workshop_id
    )
    db.add(new_registration)
    db.commit()
    db.refresh(new_registration)

    return {"message": "Đăng ký thành công", "data": new_registration}
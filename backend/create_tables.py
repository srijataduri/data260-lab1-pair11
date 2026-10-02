from backend.app import models  # noqa: F401
from backend.app import models_assistant  # noqa: F401  (Xu: Part B/C tables)
from backend.app.database import Base, engine


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("Student and company tables created successfully.")
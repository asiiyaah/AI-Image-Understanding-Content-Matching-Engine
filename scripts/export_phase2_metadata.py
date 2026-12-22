import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.session import SessionLocal, get_engine
from app.models.image import Image

OUTPUT_PATH = PROJECT_ROOT / "PHASE2_METADATA_EXPORT.json"

def main() -> None:
    db = SessionLocal(bind=get_engine())
    try:
        images = db.query(Image).order_by(Image.filename).all()

        records = [
            {
                "id": str(img.id),
                "filename": img.filename,
                "processing_status": img.processing_status,
                "subject": img.subject,
                "category": img.category,
                "activity": img.activity,
                "environment": img.environment,
                "interactions": img.interactions,
                "attributes": img.attributes,
                "caption": img.caption,
                "confidence": img.confidence,
            }
            for img in images
        ]

        OUTPUT_PATH.write_text(
            json.dumps(records, indent=2, default=str),
            encoding="utf-8",
        )

        print(f"Exported {len(records)} image records.")
        print(f"Output: {OUTPUT_PATH}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

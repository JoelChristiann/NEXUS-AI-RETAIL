import json
import uuid
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.campaign import Campaign
from app.models.dataset import Dataset
from app.models.user import User
from app.schemas.campaign import CampaignCreate
from app.services.campaign_service import generate_campaign
from app.services.dataset_service import calculate_analytics, clean_column_names, ensure_dataset_path, read_dataset

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


def serialize_campaign(campaign: Campaign, dataset_name: str, include_details: bool = True) -> dict:
    created_at = campaign.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    data = {
        "id": campaign.id,
        "dataset_id": campaign.dataset_id,
        "dataset_name": dataset_name,
        "goal": campaign.goal,
        "channels": json.loads(campaign.channels_json),
        "generator": campaign.generator,
        "created_at": created_at.isoformat(),
    }
    if include_details:
        data.update(
            {
                "brief": json.loads(campaign.brief_json),
                "content": json.loads(campaign.content_json),
                "verification": json.loads(campaign.verification_json),
            }
        )
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == payload.dataset_id, Dataset.owner_id == user.id)
        .first()
    )
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset tidak ditemukan.")
    if dataset.status != "validated":
        raise HTTPException(status_code=409, detail="Dataset harus berhasil divalidasi sebelum dibuatkan kampanye.")

    try:
        df = read_dataset(ensure_dataset_path(db, dataset), dataset.file_type)
        df.columns = clean_column_names(list(df.columns))
        analytics = calculate_analytics(df, json.loads(dataset.mapping_json))
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Analisis dataset gagal. Periksa kembali pemetaan kolom.") from exc

    result = generate_campaign(analytics, payload.goal, payload.channels)
    campaign = Campaign(
        id=str(uuid.uuid4()),
        owner_id=user.id,
        dataset_id=dataset.id,
        goal=payload.goal,
        channels_json=json.dumps(payload.channels, ensure_ascii=False),
        brief_json=json.dumps(result["brief"], ensure_ascii=False, default=str),
        content_json=json.dumps(result["content"], ensure_ascii=False),
        verification_json=json.dumps(result["verification"], ensure_ascii=False),
        generator=result["generator"],
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return serialize_campaign(campaign, dataset.filename)


@router.get("")
def list_campaigns(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.owner_id == user.id)
        .order_by(Campaign.created_at.desc())
        .all()
    )
    names = dict(
        db.query(Dataset.id, Dataset.filename).filter(Dataset.owner_id == user.id).all()
    )
    items = [
        serialize_campaign(item, names.get(item.dataset_id, "Dataset dihapus"), include_details=False)
        for item in campaigns
    ]
    return {"items": items, "total": len(items)}


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_campaign(campaign_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.owner_id == user.id).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Kampanye tidak ditemukan.")
    db.delete(campaign)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{campaign_id}")
def get_campaign(campaign_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.owner_id == user.id).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Kampanye tidak ditemukan.")
    dataset = db.query(Dataset.filename).filter(Dataset.id == campaign.dataset_id).first()
    return serialize_campaign(campaign, dataset[0] if dataset else "Dataset dihapus")

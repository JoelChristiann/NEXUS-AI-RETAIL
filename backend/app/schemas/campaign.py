from pydantic import BaseModel, Field, field_validator

DEFAULT_CHANNELS = ["Instagram", "WhatsApp", "Marketplace"]


class CampaignCreate(BaseModel):
    dataset_id: str = Field(min_length=36, max_length=36)
    goal: str = Field(min_length=5, max_length=300)
    channels: list[str] = Field(default_factory=lambda: list(DEFAULT_CHANNELS), min_length=1, max_length=5)

    @field_validator("goal")
    @classmethod
    def strip_goal(cls, value: str) -> str:
        return value.strip()

    @field_validator("channels")
    @classmethod
    def clean_channels(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for channel in value:
            name = channel.strip()[:40]
            if name and name.lower() not in {item.lower() for item in cleaned}:
                cleaned.append(name)
        if not cleaned:
            raise ValueError("Pilih minimal satu channel.")
        return cleaned

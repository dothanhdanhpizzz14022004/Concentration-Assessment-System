from pydantic import BaseModel, Field, field_validator


class NewSession(BaseModel):
    name: str = "Buoi hoc"
    video_name: str | None = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Ten buoi hoc khong duoc de trong")
        return value


class Observation(BaseModel):
    seat: str
    person_id: str | None = None
    id_conf: float | None = Field(default=None, ge=-1, le=1)
    behavior: str
    conf: float = Field(ge=0, le=1)
    seconds: float = Field(gt=0, le=5)


class Packet(BaseModel):
    t: float = Field(ge=0)
    length: float = Field(gt=0, le=5)
    observations: list[Observation]

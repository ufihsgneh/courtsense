from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


GestureClass = Literal[
    "blocking", "player_control_foul", "foul_signal", "foul_mention", "free_throw", "stoppage", "other", "unknown",
    "shooting_foul", "personal_foul", "loose_ball_foul", "offensive_foul", "technical_foul", "double_technical",
    "flagrant", "unsportsmanlike", "travel", "double_dribble", "carrying", "out_of_bounds", "backcourt", "kick_ball",
    "goaltending", "basket_interference", "three_seconds", "eight_seconds", "shot_clock", "five_seconds", "holding", "pushing",
]
EventStatus = Literal["confirmed", "provisional", "rejected"]


class Event(BaseModel):
    event_id: str
    video_id: str
    start_time: float = Field(ge=0)
    end_time: float = Field(ge=0)
    gesture_type: GestureClass
    status: EventStatus
    fouling_team: Optional[str] = None
    shooting_context: Optional[bool] = None
    evidence: list[str] = []
    missing_information: list[str] = []
    source: str = "local_vlm"
    observed_outcome: Optional[str] = None
    evidence_time: Optional[float] = None
    facts: dict = Field(default_factory=dict)
    rule_id: Optional[str] = None
    record_url: Optional[str] = None
    game_clock: Optional[str] = None
    period: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None

    @model_validator(mode="after")
    def ordered_time(self):
        if self.end_time < self.start_time:
            raise ValueError("end_time precedes start_time")
        return self


class Explanation(BaseModel):
    event_id: str
    headline: str
    general_rule: str
    consequence: Optional[str] = None
    limitations: list[str] = []
    evidence: list[str] = []
    animation: Optional[str] = None
    steps: list[dict] = Field(default_factory=list)
    rule_id: Optional[str] = None
    rule_title: Optional[str] = None
    source_label: Optional[str] = None


class Question(BaseModel):
    focus_context: dict | None = None
    text: str
    current_event_id: Optional[str] = None
    asked_at_video_time: Optional[float] = None
    mode: Literal["timing_aware", "instant_full"] = "timing_aware"
    conversation: list[dict] = Field(default_factory=list, max_length=12)


class Answer(BaseModel):
    event_id: Optional[str]
    intent: str
    text: str
    needs_event_selection: bool = False
    candidates: list[Event] = []
    animation: Optional[str] = None
    sources: list[dict] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    model_used: Optional[str] = None


class InteractionLog(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    video_id: str = Field(max_length=150)
    mode: Literal["timing_aware", "instant_full"]
    video_time: float = Field(ge=0)
    action: str = Field(min_length=1, max_length=60)
    payload: dict = Field(default_factory=dict)

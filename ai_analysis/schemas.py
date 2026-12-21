
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# BASE MODEL
# ============================================================

class PostSenseBaseModel(BaseModel):
    """
    Shared rules for all PostSense data models.
    """

    model_config = ConfigDict(extra="forbid")


# ============================================================
# 1. IMAGE FEATURES
# ============================================================


class ImageFeatures(PostSenseBaseModel):

    # Average color
    average_color_rgb: tuple[int, int, int] | None = None

    # Normalized measurements
    brightness: float | None = Field(default=None, ge=0, le=1)
    saturation: float | None = Field(default=None, ge=0, le=1)
    contrast: float | None = Field(default=None, ge=0, le=1)

    # Dominant colors, expressed as HEX
    dominant_colors: list[str] = Field(default_factory=list)

    # Color characteristics
    color_temperature: Literal["warm", "neutral", "cool"] | None = None
    average_hue_degrees: float | None = Field(default=None, ge=0, le=360)
    color_diversity: float | None = Field(default=None, ge=0, le=1)

    # Lighting characteristics
    highlight_percentage: float | None = Field(default=None, ge=0, le=100)
    shadow_percentage: float | None = Field(default=None, ge=0, le=100)

    # Dimensions and orientation
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    aspect_ratio: float | None = Field(default=None, gt=0)
    orientation: Literal[
        "portrait", "landscape", "square", "other"
    ] | None = None

    # Image detail measurements
    sharpness: float | None = Field(default=None, ge=0)
    blur_score: float | None = Field(default=None, ge=0, le=1)
    edge_density: float | None = Field(default=None, ge=0, le=1)


# ============================================================
# 2. SUBJECT FEATURES
# ============================================================

class SubjectFeatures(PostSenseBaseModel):

    face_count: int | None = Field(default=None, ge=0)
    people_count: int | None = Field(default=None, ge=0)
    animal_count: int | None = Field(default=None, ge=0)

    # Example: ["dog", "coffee cup", "sofa", "flower"]
    objects: list[str] = Field(default_factory=list)

    # Broad categories of the main subject
    main_subject: str | None = None

    # Is a person or animal visibly present?
    human_present: bool | None = None
    animal_present: bool | None = None


# ============================================================
# 3. COMPOSITION FEATURES
# ============================================================

class CompositionFeatures(PostSenseBaseModel):

    orientation: Literal[
        "portrait",
        "landscape",
        "square",
        "other"
    ] | None = None

    photography_type: Literal[
        "portrait",
        "product",
        "lifestyle",
        "food",
        "landscape",
        "event",
        "architecture",
        "graphic",
        "other"
    ] | None = None

    shot_type: Literal[
        "extreme_close_up",
        "close_up",
        "medium_shot",
        "wide_shot",
        "extreme_wide_shot",
        "unknown"
    ] | None = None

    rule_of_thirds: bool | None = None
    symmetry: bool | None = None
    centered_subject: bool | None = None

    # Estimated background blur, normalized from 0 to 1
    depth_of_field: float | None = Field(default=None, ge=0, le=1)

    # Estimated visual clutter/complexity, normalized from 0 to 1
    visual_complexity: float | None = Field(default=None, ge=0, le=1)

    negative_space: float | None = Field(default=None, ge=0, le=1)

    background_blur: bool | None = None
    leading_lines: bool | None = None


# ============================================================
# 4. EMOTION FEATURES
# ============================================================

class EmotionFeatures(PostSenseBaseModel):

    # AI-estimated emotion scores, each from 0 to 1.
    # These are not percentages of viewers who felt an emotion.

    joy: float | None = Field(default=None, ge=0, le=1)
    awe: float | None = Field(default=None, ge=0, le=1)
    sadness: float | None = Field(default=None, ge=0, le=1)
    anger: float | None = Field(default=None, ge=0, le=1)
    compassion: float | None = Field(default=None, ge=0, le=1)
    excitement: float | None = Field(default=None, ge=0, le=1)
    curiosity: float | None = Field(default=None, ge=0, le=1)
    nostalgia: float | None = Field(default=None, ge=0, le=1)
    inspiration: float | None = Field(default=None, ge=0, le=1)
    humor: float | None = Field(default=None, ge=0, le=1)

    # Other emotions the AI identifies
    other_emotions: dict[str, float] = Field(default_factory=dict)

    emotional_intensity: float | None = Field(
        default=None, ge=0, le=1
    )

    overall_valence: float | None = Field(
        default=None, ge=-1, le=1
    )


# ============================================================
# 5. TEXT AND BRANDING FEATURES
# ============================================================

class TextBrandingFeatures(PostSenseBaseModel):

    text_present: bool | None = None

    # Percentage of image area occupied by text, from 0 to 100
    text_coverage_percent: float | None = Field(
        default=None, ge=0, le=100
    )

    text_content: str | None = None

    text_colors: list[str] = Field(default_factory=list)

    logo_present: bool | None = None

    # Percentage of image area occupied by logo, from 0 to 100
    logo_coverage_percent: float | None = Field(
        default=None, ge=0, le=100
    )

    logo_position: str | None = None

    call_to_action_present: bool | None = None


# ============================================================
# 6. CAPTION FEATURES
# ============================================================

class CaptionFeatures(PostSenseBaseModel):

    original_caption: str | None = None

    word_count: int | None = Field(default=None, ge=0)

    hashtag_count: int | None = Field(default=None, ge=0)

    hashtag_list: list[str] = Field(default_factory=list)

    emoji_count: int | None = Field(default=None, ge=0)

    question_count: int | None = Field(default=None, ge=0)

    # Sentiment scale:
    # -1 = very negative
    #  0 = neutral
    # +1 = very positive
    sentiment_score: float | None = Field(
        default=None, ge=-1, le=1
    )

    call_to_action_present: bool | None = None

    storytelling_present: bool | None = None


# ============================================================
# 7. TIMING FEATURES
# ============================================================

class TimingFeatures(PostSenseBaseModel):

    # Timezone used to interpret the post timestamp
    timezone: str | None = None

    # Derived from the timestamp in the selected timezone
    day_of_week: str | None = None

    hour_of_day: int | None = Field(
        default=None, ge=0, le=23
    )

    weekend: bool | None = None


# ============================================================
# 8. PERFORMANCE DATA
# ============================================================

class PerformanceData(PostSenseBaseModel):

    followers_at_post: int | None = Field(default=None, ge=0)

    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    saves: int | None = Field(default=None, ge=0)

    views: int | None = Field(default=None, ge=0)
    reach: int | None = Field(default=None, ge=0)
    impressions: int | None = Field(default=None, ge=0)

    engagement_rate: float | None = Field(default=None, ge=0)


# ============================================================
# 9. AI EXTRACTION METADATA
# ============================================================

class AIExtractionMetadata(PostSenseBaseModel):

    extraction_status: Literal[
        "not_started",
        "in_progress",
        "completed",
        "failed",
        "partially_completed"
    ] = "not_started"

    model_name: str | None = None
    model_version: str | None = None

    extraction_timestamp: datetime | None = None

    # Overall confidence in the extraction, from 0 to 1
    confidence_score: float | None = Field(
        default=None, ge=0, le=1
    )

    # Allows us to keep the original AI response for auditing
    raw_ai_response: dict | None = None


# ============================================================
# 10. MAIN POSTSENSE POST MODEL
# ============================================================

class PostFeatures(PostSenseBaseModel):

    # Instagram identification
    post_id: str
    account_id: str | None = None
    permalink: str | None = None

    timestamp: datetime
    media_type: Literal[
        "IMAGE",
        "VIDEO",
        "CAROUSEL",
        "UNKNOWN"
    ] = "UNKNOWN"

    # Media-specific information
    carousel_slide_count: int | None = Field(
        default=None, ge=1
    )

    video_duration_seconds: float | None = Field(
        default=None, ge=0
    )

    # Nested feature groups
    image: ImageFeatures = Field(default_factory=ImageFeatures)
    subject: SubjectFeatures = Field(default_factory=SubjectFeatures)
    composition: CompositionFeatures = Field(
        default_factory=CompositionFeatures
    )
    emotion: EmotionFeatures = Field(default_factory=EmotionFeatures)
    branding: TextBrandingFeatures = Field(
        default_factory=TextBrandingFeatures
    )
    caption: CaptionFeatures = Field(default_factory=CaptionFeatures)
    timing: TimingFeatures = Field(default_factory=TimingFeatures)
    performance: PerformanceData = Field(
        default_factory=PerformanceData
    )
    ai_metadata: AIExtractionMetadata = Field(
        default_factory=AIExtractionMetadata
    )

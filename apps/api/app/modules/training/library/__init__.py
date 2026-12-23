"""The exercise library and weekly templates as data (B10, EXL-1). The loader
(`python -m app.admin load-library`) stores them as waiting for a trainer's approval."""

from app.modules.training.library.arms import ARMS
from app.modules.training.library.back import BACK
from app.modules.training.library.cardio import CARDIO
from app.modules.training.library.chest import CHEST
from app.modules.training.library.core import CORE
from app.modules.training.library.legs import LEGS
from app.modules.training.library.shoulders import SHOULDERS
from app.modules.training.library.templates import TEMPLATES

EXERCISES = [*CHEST, *BACK, *SHOULDERS, *ARMS, *LEGS, *CORE, *CARDIO]

__all__ = ["EXERCISES", "TEMPLATES"]

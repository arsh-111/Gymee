"""Trainers (TRN-1, TRN-3, TRN-7, TRN-9 to TRN-13, APP-5, USR-14). The only file other
modules import; the work is in profiles.py, engagements.py and assignments.py."""

from app.modules.trainers.assignments import (
    assign,
    assign_template,
    check_item,
    delete_own_assignments,
    delete_template,
    list_templates,
    own_assignments,
    remove_item,
    save_template,
)
from app.modules.trainers.engagements import (
    accept,
    decline,
    own_engagements,
    pickable_members,
    propose,
    set_shares,
    trainee_view,
    trainer_engagements,
    trainer_left,
)
from app.modules.trainers.engagements import describe as describe_engagement
from app.modules.trainers.engagements import end as end_engagement
from app.modules.trainers.profiles import (
    add_trainer,
    find_own_trainer,
    get_trainer,
    list_trainers,
    own_trainer,
    resend_invitation,
    save_own_profile,
    set_own_photo,
)
from app.modules.trainers.profiles import describe as describe_trainer

__all__ = [
    "accept",
    "add_trainer",
    "assign",
    "assign_template",
    "check_item",
    "decline",
    "delete_own_assignments",
    "delete_template",
    "describe_engagement",
    "describe_trainer",
    "end_engagement",
    "find_own_trainer",
    "get_trainer",
    "list_templates",
    "list_trainers",
    "own_assignments",
    "own_engagements",
    "own_trainer",
    "pickable_members",
    "propose",
    "remove_item",
    "resend_invitation",
    "save_own_profile",
    "save_template",
    "set_own_photo",
    "set_shares",
    "trainee_view",
    "trainer_engagements",
    "trainer_left",
]

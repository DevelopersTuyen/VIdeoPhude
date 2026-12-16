"""A bounded library of trusted cartoon actor actions, independent of renderers."""

import re
import unicodedata
from dataclasses import dataclass

from video_ai_studio.domain.workflow import WorkflowError

ACTOR_ACTIONS = {
    "duck": ("idle", "point", "faint", "complain", "run_loop"),
    "pig": ("idle", "sneak", "eat", "gloat", "breathe_fire"),
    "dog": ("idle", "sleep", "wake", "approach", "reveal_sauce", "bbq"),
}


@dataclass(frozen=True)
class ActorAction:
    actor: str
    action: str

    def validate(self):
        if (
            not isinstance(self.actor, str)
            or self.actor not in ACTOR_ACTIONS
            or not isinstance(self.action, str)
            or self.action not in ACTOR_ACTIONS[self.actor]
        ):
            raise WorkflowError("animation.invalid")


def validate_actions(actions):
    if not isinstance(actions, tuple) or len(actions) > 3:
        raise WorkflowError("animation.invalid")
    actors = set()
    for action in actions:
        if not isinstance(action, ActorAction):
            raise WorkflowError("animation.invalid")
        action.validate()
        if action.actor in actors:
            raise WorkflowError("animation.invalid")
        actors.add(action.actor)


def ground_actions(visual, actions):
    """Keep explicit movements from scene text from being lost to a model's idle guesses.

    This is a small action lexicon for this rig, not general language understanding.
    Human edits bypass it. Only the current scene's visual description is examined.
    """
    validate_actions(actions)
    if not isinstance(visual, str):
        raise WorkflowError("animation.invalid")
    visual = re.sub(r"\bchó\b", "dog", unicodedata.normalize("NFC", visual.lower()))
    text = "".join(
        c for c in unicodedata.normalize("NFD", visual) if not unicodedata.combining(c)
    ).replace("đ", "d")
    names = {"vit": "duck", "duck": "duck", "heo": "pig", "pig": "pig", "cho": "dog", "dog": "dog"}
    mentions = list(re.finditer(r"\b(vit|duck|heo|pig|cho(?= vang)|dog)\b", text))
    rules = {
        "duck": (
            ("faint", r"gia ngat|ngat|nam (?:tren )?dat|faint|falls?"),
            ("run_loop", r"\bchay\b|\brun(?:s|ning)?\b"),
            ("point", r"chi (?:tay|vao)|\bpoint"),
            ("complain", r"ngo ngac|dia (?:da )?trong|complain"),
        ),
        "pig": (
            ("breathe_fire", r"phun lua|breath\w* fire"),
            ("eat", r"(?:an|nuot)(?: het)? xuc xich|\beat(?:s|ing)?\b"),
            ("gloat", r"xoa bung|an no|gloat|full belly"),
            ("sneak", r"ron ren|sneak|tiptoe"),
        ),
        "dog": (
            ("bbq", r"nuong|grill|bbq|barbecue"),
            ("reveal_sauce", r"tuong ot|sauce|chili bottle"),
            ("wake", r"giat minh|thuc day|mo mat|\bwake|waking"),
            ("sleep", r"\bngu\b|sleep"),
            ("approach", r"toi kiem tra|chay toi|di toi|approach|walk.*check"),
        ),
    }
    selected = {a.actor: a.action for a in actions}
    for i, mention in enumerate(mentions):
        actor = names[mention[1]]
        clause = text[
            mention.end() : mentions[i + 1].start() if i + 1 < len(mentions) else len(text)
        ]
        # Do not interpret a negated instruction as an action.
        if re.search(r"\b(?:khong|don't|does not|not)\b", clause):
            continue
        for action, pattern in rules[actor]:
            if re.search(pattern, clause):
                selected[actor] = action
                break
        else:
            if re.search(r"ngac nhien|surpris|dung yen|\bidle\b", clause):
                selected[actor] = "idle"
    return tuple(
        ActorAction(actor, selected[actor]) for actor in ACTOR_ACTIONS if actor in selected
    )

# ============================================================
# MOODBLOOM — CONTENT ENGINE
# ============================================================
# Handles:
#   🕵️ Mysteries
#   🎁 Mystery Box Rewards
#   📊 User content history
#
# Works with:
#   mystery_engine.py
#   reward_engine.py
#
# Data is stored inside:
#   data/content/
#   data/user_content/
# ============================================================

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

CONTENT_DIR = DATA_DIR / "content"

USER_CONTENT_DIR = DATA_DIR / "user_content"


MYSTERIES_FILE = CONTENT_DIR / "mysteries.json"

REWARDS_FILE = CONTENT_DIR / "rewards.json"

HISTORY_FILE = USER_CONTENT_DIR / "history.json"



# ============================================================
# DEFAULT MYSTERIES
# ============================================================

DEFAULT_MYSTERIES = [
    {
        "id": "three_flowers",
        "title": "🌸 The Three Flowers",
        "description": (
            "Three flowers are placed on a table. "
            "Only one contains the hidden clue."
        ),
        "difficulty": "easy",
        "reward_xp": 30,
        "answer": 2,
        "hint": (
            "Look carefully at the order of the flowers."
        ),
    },
    {
        "id": "missing_book",
        "title": "📖 The Missing Book",
        "description": (
            "A book disappears from a locked room. "
            "There are three possible suspects."
        ),
        "difficulty": "medium",
        "reward_xp": 50,
        "answer": 1,
        "hint": (
            "Think about who had access to the room."
        ),
    },
    {
        "id": "silent_clock",
        "title": "🕰️ The Silent Clock",
        "description": (
            "A clock stops at exactly 12:12 every night. "
            "What is causing it?"
        ),
        "difficulty": "medium",
        "reward_xp": 60,
        "answer": 3,
        "hint": (
            "The time itself is part of the clue."
        ),
    },
]


# ============================================================
# DEFAULT REWARDS
# ============================================================

DEFAULT_REWARDS = [
    {
        "id": "tiny_bloom",
        "name": "🌱 Tiny Bloom",
        "description": "A small reward for a small win.",
        "type": "xp",
        "value": 10,
        "rarity": "common",
        "weight": 40,
    },
    {
        "id": "happy_bloom",
        "name": "🌸 Happy Bloom",
        "description": "A little extra positivity.",
        "type": "xp",
        "value": 25,
        "rarity": "common",
        "weight": 30,
    },
    {
        "id": "golden_bloom",
        "name": "✨ Golden Bloom",
        "description": "A rare and valuable bloom.",
        "type": "xp",
        "value": 50,
        "rarity": "rare",
        "weight": 15,
    },
    {
        "id": "mystery_seed",
        "name": "🌱 Mystery Seed",
        "description": (
            "A mysterious seed. Something may grow from it later."
        ),
        "type": "item",
        "value": 1,
        "rarity": "rare",
        "weight": 8,
    },
    {
        "id": "mystery_token",
        "name": "🔮 Mystery Token",
        "description": (
            "A token connected to the Mystery system."
        ),
        "type": "item",
        "value": 1,
        "rarity": "epic",
        "weight": 5,
    },
]


# ============================================================
# CONTENT ENGINE
# ============================================================

class ContentEngine:
    """
    Central content manager for MoodBloom.

    Responsible for:
        - mysteries
        - rewards
        - user history
    """

    def __init__(self) -> None:

        self._ensure_directories()

        self.mysteries = self._load_or_create(
            MYSTERIES_FILE,
            DEFAULT_MYSTERIES,
        )

        self.rewards = self._load_or_create(
            REWARDS_FILE,
            DEFAULT_REWARDS,
        )

        # Story feature was removed: drop its leftovers from data saved by older versions.
        self.rewards = [r for r in self.rewards if isinstance(r, dict) and r.get("id") != "story_ticket"]
        try:
            (CONTENT_DIR / "stories.json").unlink(missing_ok=True)
        except OSError:
            pass

        self.history = self._load_or_create(
            HISTORY_FILE,
            {},
        )

    # ========================================================
    # DIRECTORY SETUP
    # ========================================================

    @staticmethod
    def _ensure_directories() -> None:

        CONTENT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        USER_CONTENT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

    # ========================================================
    # FILE HELPERS
    # ========================================================

    @staticmethod
    def _load_or_create(
        path: Path,
        default: Any,
    ) -> Any:

        if not path.exists():

            ContentEngine._save_file(
                path,
                default,
            )

            return default

        try:

            with open(
                path,
                "r",
                encoding="utf-8",
            ) as file:

                return json.load(file)

        except (
            json.JSONDecodeError,
            OSError,
            TypeError,
        ):

            ContentEngine._save_file(
                path,
                default,
            )

            return default

    @staticmethod
    def _save_file(
        path: Path,
        data: Any,
    ) -> None:

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary = path.with_suffix(
            path.suffix + ".tmp"
        )

        with open(
            temporary,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False,
            )

        temporary.replace(path)

    # ========================================================
    # SAVE METHODS
    # ========================================================


    def _save_mysteries(self) -> None:

        self._save_file(
            MYSTERIES_FILE,
            self.mysteries,
        )

    def _save_rewards(self) -> None:

        self._save_file(
            REWARDS_FILE,
            self.rewards,
        )

    def _save_history(self) -> None:

        self._save_file(
            HISTORY_FILE,
            self.history,
        )

    # ========================================================
    # USER HISTORY
    # ========================================================

    def _user_key(
        self,
        user_id: int,
    ) -> str:

        return str(user_id)

    def _new_user_history(self) -> Dict[str, Any]:

        return {
            "mysteries_seen": [],
            "mystery_completions": [],
            "box_opens": 0,
            "rewards_received": [],
        }

    def get_user_history(
        self,
        user_id: int,
    ) -> Dict[str, Any]:

        key = self._user_key(user_id)

        if key not in self.history:

            self.history[key] = self._new_user_history()

            self._save_history()

        history = self.history[key]

        # Backward compatibility.
        defaults = self._new_user_history()

        for field, value in defaults.items():

            if field not in history:

                history[field] = value

        return history






    # ========================================================
    # MYSTERIES
    # ========================================================

    def get_all_mysteries(
        self,
    ) -> List[Dict[str, Any]]:

        return list(self.mysteries)

    def get_mystery_by_id(
        self,
        mystery_id: str,
    ) -> Optional[Dict[str, Any]]:

        for mystery in self.mysteries:

            if mystery.get("id") == mystery_id:

                return mystery

        return None

    def get_mystery(
        self,
        user_id: Optional[int] = None,
        difficulty: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:

        mysteries = list(
            self.mysteries
        )

        if difficulty:

            difficulty = difficulty.lower().strip()

            matching = [
                mystery
                for mystery in mysteries
                if str(
                    mystery.get(
                        "difficulty",
                        "",
                    )
                ).lower() == difficulty
            ]

            if matching:

                mysteries = matching

        if user_id is not None:

            history = self.get_user_history(
                user_id
            )

            seen = set(
                history.get(
                    "mysteries_seen",
                    [],
                )
            )

            unseen = [
                mystery
                for mystery in mysteries
                if mystery.get("id") not in seen
            ]

            if unseen:

                mysteries = unseen

        if not mysteries:

            return None

        selected = random.choice(
            mysteries
        )

        if user_id is not None:

            history = self.get_user_history(
                user_id
            )

            mystery_id = selected.get("id")

            if (
                mystery_id
                and mystery_id
                not in history["mysteries_seen"]
            ):

                history["mysteries_seen"].append(
                    mystery_id
                )

                self._save_history()

        return selected

    def mark_mystery_seen(
        self,
        user_id: int,
        mystery_id: str,
    ) -> None:

        history = self.get_user_history(
            user_id
        )

        if (
            mystery_id
            not in history["mysteries_seen"]
        ):

            history["mysteries_seen"].append(
                mystery_id
            )

            self._save_history()

    def check_mystery_answer(
        self,
        mystery_id: str,
        answer_index: int,
    ) -> Dict[str, Any]:

        mystery = self.get_mystery_by_id(
            mystery_id
        )

        if not mystery:

            return {
                "success": False,
                "correct": False,
                "message": "Mystery not found.",
            }

        try:

            correct_answer = int(
                mystery.get(
                    "answer",
                    -1,
                )
            )

            selected_answer = int(
                answer_index
            )

        except (
            TypeError,
            ValueError,
        ):

            return {
                "success": False,
                "correct": False,
                "message": "Invalid answer.",
            }

        correct = (
            selected_answer
            == correct_answer
        )

        return {
            "success": True,
            "correct": correct,
            "xp": int(
                mystery.get(
                    "reward_xp",
                    0,
                )
            ) if correct else 0,
            "hint": mystery.get(
                "hint",
                "",
            ),
        }

    def complete_mystery(
        self,
        user_id: int,
        mystery_id: str,
        correct: bool = True,
        reward_xp: Optional[int] = None,
    ) -> Dict[str, Any]:

        history = self.get_user_history(
            user_id
        )

        completion = {
            "mystery_id": mystery_id,
            "correct": bool(correct),
            "reward_xp": int(
                reward_xp or 0
            ),
        }

        history["mystery_completions"].append(
            completion
        )

        self._save_history()

        return {
            "success": True,
            "mystery_id": mystery_id,
            "correct": bool(correct),
            "xp": int(
                reward_xp or 0
            ),
        }

    # ========================================================
    # MYSTERY BOX
    # ========================================================

    def get_mystery_box_reward(
        self,
        user_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:

        if not self.rewards:

            return None

        valid_rewards = []

        weights = []

        for reward in self.rewards:

            try:

                weight = float(
                    reward.get(
                        "weight",
                        1,
                    )
                )

            except (
                TypeError,
                ValueError,
            ):

                weight = 1

            if weight > 0:

                valid_rewards.append(
                    reward
                )

                weights.append(
                    weight
                )

        if not valid_rewards:

            return None

        reward = random.choices(
            valid_rewards,
            weights=weights,
            k=1,
        )[0]

        if user_id is not None:

            history = self.get_user_history(
                user_id
            )

            history["box_opens"] = (
                int(
                    history.get(
                        "box_opens",
                        0,
                    )
                )
                + 1
            )

            history["rewards_received"].append(
                {
                    "reward_id": reward.get(
                        "id"
                    ),
                    "name": reward.get(
                        "name"
                    ),
                    "type": reward.get(
                        "type"
                    ),
                    "value": reward.get(
                        "value",
                        0,
                    ),
                }
            )

            self._save_history()

        return dict(reward)

    # ========================================================
    # REWARDS
    # ========================================================

    def get_all_rewards(
        self,
    ) -> List[Dict[str, Any]]:

        return list(self.rewards)

    def get_reward_by_id(
        self,
        reward_id: str,
    ) -> Optional[Dict[str, Any]]:

        for reward in self.rewards:

            if reward.get("id") == reward_id:

                return reward

        return None

    # ========================================================
    # ADD CONTENT
    # ========================================================


    def add_mystery(
        self,
        mystery: Dict[str, Any],
    ) -> bool:

        mystery_id = mystery.get(
            "id"
        )

        if not mystery_id:

            return False

        existing = self.get_mystery_by_id(
            mystery_id
        )

        if existing:

            return False

        self.mysteries.append(
            mystery
        )

        self._save_mysteries()

        return True

    def add_reward(
        self,
        reward: Dict[str, Any],
    ) -> bool:

        reward_id = reward.get(
            "id"
        )

        if not reward_id:

            return False

        existing = self.get_reward_by_id(
            reward_id
        )

        if existing:

            return False

        self.rewards.append(
            reward
        )

        self._save_rewards()

        return True

    # ========================================================
    # STATS
    # ========================================================

    def get_stats(self) -> Dict[str, int]:

        total_mystery_completions = 0
        total_box_opens = 0

        for history in self.history.values():

            if not isinstance(
                history,
                dict,
            ):
                continue

            total_mystery_completions += len(
                history.get(
                    "mystery_completions",
                    [],
                )
            )

            total_box_opens += int(
                history.get(
                    "box_opens",
                    0,
                )
            )

        return {
            "mysteries": len(
                self.mysteries
            ),
            "rewards": len(
                self.rewards
            ),
            "users": len(
                self.history
            ),
            "mystery_completions": (
                total_mystery_completions
            ),
            "box_opens": (
                total_box_opens
            ),
        }

    # ========================================================
    # RESET USER HISTORY
    # ========================================================

    def reset_user_history(
        self,
        user_id: int,
    ) -> None:

        key = self._user_key(
            user_id
        )

        self.history[key] = (
            self._new_user_history()
        )

        self._save_history()

    # ========================================================
    # RESET CONTENT
    # ========================================================

    def reset_content_to_defaults(
        self,
    ) -> None:

        self.mysteries = list(
            DEFAULT_MYSTERIES
        )

        self.rewards = list(
            DEFAULT_REWARDS
        )

        self._save_mysteries()
        self._save_rewards()


# ============================================================
# GLOBAL ENGINE
# ============================================================

content_engine = ContentEngine()


# ============================================================
# CONVENIENCE FUNCTIONS
# ============================================================



def get_mystery(
    user_id: Optional[int] = None,
    difficulty: Optional[str] = None,
) -> Optional[Dict[str, Any]]:

    return content_engine.get_mystery(
        user_id=user_id,
        difficulty=difficulty,
    )


def get_mystery_box_reward(
    user_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:

    return content_engine.get_mystery_box_reward(
        user_id=user_id,
    )


# ============================================================
# MODULE EXPORTS
# ============================================================

__all__ = [
    "ContentEngine",
    "content_engine",
    "get_mystery",
    "get_mystery_box_reward",
    "DEFAULT_MYSTERIES",
    "DEFAULT_REWARDS",
]
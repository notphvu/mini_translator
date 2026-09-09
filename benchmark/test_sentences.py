# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Shared test data module for STT, Translation, and TTS benchmarks."""

LANG_NAMES = {
    "en": "English",
    "ru": "Russian",
    "vi": "Vietnamese",
}

SENTENCES = {
    "en": [
        "Hello, how can I help you today?",
        "Where is the nearest train station?",
        "I would like a cup of hot black coffee with sugar.",
        "Could you please tell me how much this costs in local currency?",
        "The weather today is unexpectedly sunny and pleasant for an afternoon walk.",
    ],
    "ru": [
        "Здравствуйте, чем я могу вам сегодня помочь?",
        "Где находится ближайший железнодорожный вокзал?",
        "Я хотел бы чашку горячего черного кофе с сахаром.",
        "Не могли бы вы сказать мне, сколько это стоит в местной валюте?",
        "Погода сегодня неожиданно солнечная и приятная для дневной прогулки.",
    ],
    "vi": [
        "Xin chào, tôi có thể giúp gì cho bạn hôm nay?",
        "Ga xe lửa gần nhất ở đâu?",
        "Tôi muốn một tách cà phê đen nóng có đường.",
        "Bạn có thể vui lòng cho tôi biết món này giá bao nhiêu tiền địa phương không?",
        "Thời tiết hôm nay thật bất ngờ khi có nắng và dễ chịu cho một buổi đi dạo.",
    ],
}

REFERENCE_TRANSLATIONS_EN = {
    "ru": [
        "Hello, how can I help you today?",
        "Where is the nearest train station?",
        "I would like a cup of hot black coffee with sugar.",
        "Could you tell me how much this costs in local currency?",
        "The weather today is unexpectedly sunny and pleasant for an afternoon walk.",
    ],
    "vi": [
        "Hello, what can I help you with today?",
        "Where is the nearest train station?",
        "I would like a cup of hot black coffee with sugar.",
        "Could you please tell me how much this costs in local currency?",
        "The weather today is surprisingly sunny and pleasant for an afternoon walk.",
    ],
}


def get_lang_name(code: str) -> str:
    """Returns human-readable language name for given code."""
    return LANG_NAMES.get(code.lower(), code)


def resolve_lang_code(input_str: str) -> str:
    """Resolves language code from name or code."""
    s = input_str.strip().lower()
    if s in LANG_NAMES:
        return s
    for code, name in LANG_NAMES.items():
        if s == name.lower():
            return code
    return s

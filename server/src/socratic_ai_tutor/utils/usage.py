from decimal import Decimal

from socratic_ai_tutor.utils.time import is_peak_time


LLM_PRICING = {
    "off_peak": {
        "cached_input": Decimal("0.02"),
        "input": Decimal("1"),
        "output": Decimal("4"),
    },
    "peak": {
        "cached_input": Decimal("0.04"),
        "input": Decimal("2"),
        "output": Decimal("8"),
    }
}

TTS_PRICING = {
    'cosyvoice-v3-flash': {
        'input': Decimal("1"),
    },
    'cosyvoice-v3.5-flash': {
        'input': Decimal("0.8"),
    },
}


def calculate_llm_cost(model: str, prompt_cache_hit_tokens: int, prompt_cache_miss_tokens: int, completion_tokens: int):
    pricing = LLM_PRICING["peak" if is_peak_time() else "off_peak"]
    return (pricing['cached_input'] * prompt_cache_hit_tokens + pricing['input'] * prompt_cache_miss_tokens + pricing['output'] * completion_tokens) / 1000000


def calculate_tts_cost(model: str, characters: int):
    pricing = TTS_PRICING[model]
    return (pricing['input'] * characters) / 10000

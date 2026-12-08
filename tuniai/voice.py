"""Speech to text with Whisper, run locally. Derja is handled as Arabic, with craft words as a hint."""
from functools import lru_cache

from .config import WHISPER

# One script per hint: a mixed-language hint makes Whisper detect the wrong language.
HINTS = {"ar": "بلغة، شاشية، زربية، مرقوم، خلخال، خمسة، فخار سجنان، قفة، نحاس.",
         "fr": "Artisanat tunisien : balgha, chéchia, margoum, khomsa, poterie de Sejnane.",
         "en": "Tunisian crafts: balgha, chechia, margoum, khomsa, Sejnane pottery."}


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    return WhisperModel(WHISPER, device="cpu", compute_type="int8")


def transcribe(audio, language="en") -> tuple[str, str]:
    """`audio`: path or binary file object; `language`: en, fr or ar. Text is empty for silence."""
    segments, info = _model().transcribe(audio, vad_filter=True, language=language, initial_prompt=HINTS[language],
                                           beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip(), info.language

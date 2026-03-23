"""
Music generation service wrapping Meta's AudioCraft / MusicGen.

AudioCraft docs: https://github.com/facebookresearch/audiocraft
MusicGen paper: https://arxiv.org/abs/2306.05284
"""
import logging
import os
import time
from pathlib import Path
from typing import Optional

import torch
import torchaudio

from config import settings

logger = logging.getLogger(__name__)


class MusicGeneratorService:
    """Singleton service that loads MusicGen once and serves generation requests."""

    _instance: Optional["MusicGeneratorService"] = None
    _model = None
    _model_loaded: bool = False

    def __new__(cls) -> "MusicGeneratorService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def load_model(self) -> None:
        """Load MusicGen model into memory (call once at startup)."""
        if self._model_loaded:
            return

        try:
            from audiocraft.models import MusicGen  # type: ignore

            logger.info("Loading MusicGen model: %s …", settings.model_name)
            device = self._resolve_device()
            self._model = MusicGen.get_pretrained(settings.model_name)
            self._model.to(device)
            self._model_loaded = True
            logger.info("MusicGen model loaded on device: %s", device)
        except ImportError:
            logger.warning(
                "audiocraft not installed – running in MOCK mode. "
                "Install with: pip install audiocraft"
            )
            self._model_loaded = False  # stays False → mock mode
        except Exception as exc:
            logger.error("Failed to load MusicGen model: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate(
        self,
        prompt: str,
        style: Optional[str],
        duration: float,
        temperature: float = 1.0,
        top_k: int = 250,
        top_p: float = 0.0,
        cfg_coef: float = 3.0,
    ) -> dict:
        """
        Generate a music audio file from a text prompt.

        Returns a dict with keys:
          - file_path (str): absolute path to the saved .wav file
          - duration_seconds (float): actual audio length
          - model_used (str): model identifier
        """
        full_prompt = self._build_prompt(prompt, style)
        output_dir = Path(settings.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        file_name = f"{int(time.time() * 1000)}.wav"
        file_path = output_dir / file_name

        if self._model_loaded and self._model is not None:
            result = await self._generate_real(
                full_prompt, duration, temperature, top_k, top_p, cfg_coef, file_path
            )
        else:
            result = await self._generate_mock(full_prompt, duration, file_path)

        result["model_used"] = settings.model_name
        return result

    @property
    def is_loaded(self) -> bool:
        return self._model_loaded

    @property
    def device(self) -> str:
        return self._resolve_device()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_device(self) -> str:
        if settings.device == "cuda" and torch.cuda.is_available():
            return "cuda"
        return "cpu"

    def _build_prompt(self, prompt: str, style: Optional[str]) -> str:
        if style and style.lower() != "custom":
            return f"{style} music, {prompt}"
        return prompt

    async def _generate_real(
        self,
        prompt: str,
        duration: float,
        temperature: float,
        top_k: int,
        top_p: float,
        cfg_coef: float,
        file_path: Path,
    ) -> dict:
        """Run actual MusicGen inference."""
        import asyncio

        loop = asyncio.get_event_loop()

        def _run_inference():
            self._model.set_generation_params(
                duration=duration,
                temperature=temperature,
                top_k=top_k,
                top_p=top_p,
                cfg_coef=cfg_coef,
            )
            wav = self._model.generate([prompt])  # shape: (1, channels, samples)
            wav = wav[0].cpu()  # (channels, samples)
            sr = self._model.sample_rate
            torchaudio.save(str(file_path), wav, sr)
            actual_duration = wav.shape[-1] / sr
            return actual_duration

        actual_duration = await loop.run_in_executor(None, _run_inference)
        return {"file_path": str(file_path), "duration_seconds": actual_duration}

    async def _generate_mock(
        self, prompt: str, duration: float, file_path: Path
    ) -> dict:
        """
        Generate a simple sine-wave audio as placeholder when the model
        is not available. This lets the API work end-to-end without a GPU.
        """
        import asyncio
        import math

        import numpy as np
        import soundfile as sf

        logger.warning("MOCK mode: generating placeholder audio for prompt: %s", prompt)

        sample_rate = 44100
        n_samples = int(duration * sample_rate)
        t = np.linspace(0, duration, n_samples, endpoint=False)

        # Simple chord: 261 Hz (C4) + 329 Hz (E4) + 392 Hz (G4)
        audio = (
            0.3 * np.sin(2 * math.pi * 261.63 * t)
            + 0.2 * np.sin(2 * math.pi * 329.63 * t)
            + 0.2 * np.sin(2 * math.pi * 392.00 * t)
        )
        # Fade in/out (0.1 s)
        fade = int(0.1 * sample_rate)
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)

        await asyncio.to_thread(sf.write, str(file_path), audio, sample_rate)
        return {"file_path": str(file_path), "duration_seconds": duration}


# Global singleton
music_generator = MusicGeneratorService()

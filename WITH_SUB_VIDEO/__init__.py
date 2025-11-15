#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WITH_SUB_VIDEO 모듈
단일 언어 자막 있는 영상 제작 시스템
"""

from .whisper_subtitle import WhisperSubtitleGenerator
from .subtitle_overlay import SubtitleOverlay

__version__ = "3.0.0"
__all__ = [
    "WhisperSubtitleGenerator",
    "SubtitleOverlay",
]
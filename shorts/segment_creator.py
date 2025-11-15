"""
세그먼트 비디오 생성 모듈
이미지 + TTS 오디오 + 자막 → 세그먼트 비디오
"""

import subprocess
import json
import re
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class SegmentVideoCreator:
    """세그먼트 비디오 생성 클래스"""
    
    # 비디오 설정
    VIDEO_WIDTH = 1080
    VIDEO_HEIGHT = 1920
    FPS = 30
    
    # 자막 설정 (첨부 코드 video_creator_shorts.py 참고)
    ENGLISH_FONTSIZE = 50
    LINE_SPACING = 10
    CHAR_LIMIT = 35  # 한 줄당 글자 수
    BASE_Y = 1150    # 화면 중앙 (1920/2 근처)
    
    # 자막 스타일
    SUBTITLE_STYLE = {
        'fontcolor': 'white',
        'box': 1,
        'boxcolor': 'black@0.6',
        'boxborderw': 10
    }
    
    def __init__(self, assets_dir: Path):
        """
        초기화
        
        Args:
            assets_dir: assets 폴더 경로
        """
        self.assets_dir = Path(assets_dir)
        self.fonts_dir = self.assets_dir / "fonts"
        self.font_file = self.fonts_dir / "NotoSans-Bold.ttf"
        
        if not self.font_file.exists():
            logger.warning(f"⚠️ 폰트 파일 없음: {self.font_file}")
        
        logger.info(f"✅ SegmentVideoCreator 초기화")
        logger.info(f"   폰트: {self.font_file.name if self.font_file.exists() else 'None'}")
    
    def create_segment(
        self,
        image: Path,
        audio: Path,
        text: str,
        output: Path,
        silence_duration: float = 0.5
    ) -> Optional[Path]:
        """
        세그먼트 비디오 생성
        
        Args:
            image: 배경 이미지 경로
            audio: TTS 오디오 경로
            text: 자막 텍스트
            output: 출력 비디오 경로
            silence_duration: 오디오 끝에 추가할 무음 길이 (초)
            
        Returns:
            생성된 비디오 경로 (실패시 None)
        """
        try:
            # 오디오 길이 확인
            audio_duration = self._get_audio_duration(audio)
            
            if audio_duration <= 0:
                logger.warning(f"      ⚠️ 오디오 길이가 0: {audio.name}")
                return None
            
            # 총 길이 = 오디오 길이 + 무음
            total_duration = audio_duration + silence_duration
            
            # 필터 생성
            filter_complex = self._build_filter_complex(text)
            
            if not filter_complex:
                logger.warning(f"      ⚠️ 필터 생성 실패")
                return None
            
            # FFmpeg 명령어 (첨부 코드 참고)
            cmd = [
                'ffmpeg', '-y',
                '-loop', '1',
                '-i', str(image),
                '-i', str(audio),
                '-filter_complex', filter_complex,
                '-map', '[video]',
                '-map', '1:a',
                '-t', str(total_duration),
                '-c:v', 'libx264',
                '-c:a', 'aac',
                '-pix_fmt', 'yuv420p',
                '-r', str(self.FPS),
                str(output)
            ]
            
            # FFmpeg 실행
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if output.exists():
                return output
            else:
                if result.stderr:
                    logger.warning(f"      FFmpeg 오류: {result.stderr[-500:]}")
                return None
            
        except subprocess.TimeoutExpired:
            logger.warning(f"      ⏰ 타임아웃 (60초)")
            return None
        except Exception as e:
            logger.warning(f"      ❌ 세그먼트 생성 오류: {e}")
            return None
    
    def _build_filter_complex(self, text: str) -> str:
        """
        FFmpeg filter_complex 생성
        
        이미지 처리 (첨부 코드 720줄 참고):
        - scale + force_original_aspect_ratio=decrease
        - pad로 9:16 맞추고 검정 배경
        
        자막 처리:
        - drawtext로 여러 줄 추가
        """
        try:
            # 1. 텍스트 정리 및 줄바꿈
            cleaned_text = self._clean_text(text)
            lines = self._split_text_to_lines(cleaned_text)
            
            if not lines:
                return ""
            
            # 2. 필터 시작: 이미지 스케일링 + 패딩 (첨부 코드 방식)
            filter_parts = []
            
            # 배경 스케일링 (가로를 1080에 맞추고, 세로 부족하면 검정 패딩)
            filter_parts.append(
                f"[0:v]scale={self.VIDEO_WIDTH}:{self.VIDEO_HEIGHT}:"
                f"force_original_aspect_ratio=decrease,"
                f"pad={self.VIDEO_WIDTH}:{self.VIDEO_HEIGHT}:"
                f"(ow-iw)/2:(oh-ih)/2:black[bg]"
            )
            
            current_input = "bg"
            
            # 3. 자막 추가 (각 줄마다 drawtext)
            fontsize = self.ENGLISH_FONTSIZE
            line_spacing = self.LINE_SPACING
            
            # 전체 자막 높이 계산
            total_height = len(lines) * fontsize + (len(lines) - 1) * line_spacing
            start_y = self.BASE_Y - (total_height // 2)
            
            for i, line in enumerate(lines):
                if not line.strip():
                    continue
                
                # 특수문자 이스케이프 (첨부 코드 912줄 참고)
                safe_line = self._escape_for_drawtext(line)
                
                y_pos = start_y + i * (fontsize + line_spacing)
                
                output_name = f"v{i+1}"
                
                filter_parts.append(
                    f"[{current_input}]drawtext="
                    f"text='{safe_line}':"
                    f"fontfile='{self.font_file}':"
                    f"fontsize={fontsize}:"
                    f"fontcolor={self.SUBTITLE_STYLE['fontcolor']}:"
                    f"box={self.SUBTITLE_STYLE['box']}:"
                    f"boxcolor={self.SUBTITLE_STYLE['boxcolor']}:"
                    f"boxborderw={self.SUBTITLE_STYLE['boxborderw']}:"
                    f"x=(w-text_w)/2:y={y_pos}[{output_name}]"
                )
                
                current_input = output_name
            
            # 4. 최종 출력
            filter_parts.append(f"[{current_input}]null[video]")
            
            return ";".join(filter_parts)
            
        except Exception as e:
            logger.error(f"      필터 생성 오류: {e}")
            return ""
    
    def _clean_text(self, text: str) -> str:
        """
        텍스트 정리 (첨부 코드 837줄 _clean_text_for_subtitle 참고)
        
        1. 영어 축약형 → 완전형
        2. 문제되는 특수문자 제거/변환
        """
        if not text:
            return ""
        
        # 영어 축약형 확장 (첨부 코드 159줄 clean_english_for_video 참고)
        text = self._expand_contractions(text)
        
        # 연속 공백 정리
        text = re.sub(r'\s+', ' ', text.strip())
        
        # 따옴표류 제거 (첨부 코드 874줄 참고)
        quote_chars = ["'", '"', "'", "'", """, """, "`"]
        for quote in quote_chars:
            text = text.replace(quote, "")
        
        # 대시류 → 일반 하이픈
        text = text.replace('—', '-')
        text = text.replace('–', '-')
        text = text.replace('−', '-')
        
        return text.strip()
    
    def _expand_contractions(self, text: str) -> str:
        """영어 축약형 → 완전형 (첨부 코드 19줄 CONTRACTIONS_MAP 참고)"""
        contractions = {
            "it's": "it is", "It's": "It is",
            "that's": "that is", "That's": "That is",
            "don't": "do not", "Don't": "Do not",
            "doesn't": "does not", "Doesn't": "Does not",
            "didn't": "did not", "Didn't": "Did not",
            "can't": "cannot", "Can't": "Cannot",
            "won't": "will not", "Won't": "Will not",
            "wouldn't": "would not", "Wouldn't": "Would not",
            "shouldn't": "should not", "Shouldn't": "Should not",
            "couldn't": "could not", "Couldn't": "Could not",
            "isn't": "is not", "Isn't": "Is not",
            "aren't": "are not", "Aren't": "Are not",
            "wasn't": "was not", "Wasn't": "Was not",
            "weren't": "were not", "Weren't": "Were not",
            "I'm": "I am",
            "you're": "you are", "You're": "You are",
            "we're": "we are", "We're": "We are",
            "they're": "they are", "They're": "They are",
            "I've": "I have",
            "you've": "you have", "You've": "You have",
            "we've": "we have", "We've": "We have",
            "they've": "they have", "They've": "They have",
            "I'll": "I will",
            "you'll": "you will", "You'll": "You will",
            "he'll": "he will", "He'll": "He will",
            "she'll": "she will", "She'll": "She will",
            "we'll": "we will", "We'll": "We will",
            "they'll": "they will", "They'll": "They will",
        }
        
        # 긴 것부터 먼저 처리
        for contraction, expansion in sorted(contractions.items(), key=lambda x: len(x[0]), reverse=True):
            text = text.replace(contraction, expansion)
        
        return text
    
    def _split_text_to_lines(self, text: str) -> List[str]:
        """
        텍스트를 줄바꿈 (첨부 코드 1186줄 _split_space_language 참고)
        
        영어는 단어 단위로 줄바꿈
        """
        words = text.split()
        lines = []
        current_line = ""
        
        for word in words:
            test_line = f"{current_line} {word}" if current_line else word
            
            if len(test_line) <= self.CHAR_LIMIT:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        
        if current_line:
            lines.append(current_line)
        
        return lines
    
    def _escape_for_drawtext(self, text: str) -> str:
        """
        FFmpeg drawtext용 이스케이프 (첨부 코드 912줄 참고)
        
        순서 중요:
        1. 백슬래시 먼저
        2. 특수문자 이스케이프
        3. 따옴표 제거
        """
        if not text:
            return ""
        
        # 1. 백슬래시 먼저
        text = text.replace("\\", "\\\\")
        
        # 2. FFmpeg 특수문자 이스케이프
        special_chars = {
            ":": "\\:",
            ",": "\\,",
            "[": "\\[",
            "]": "\\]",
            "(": "\\(",
            ")": "\\)",
            ";": "\\;",
            "=": "\\=",
            "%": "\\%",
        }
        
        for old, new in special_chars.items():
            text = text.replace(old, new)
        
        # 3. 남은 따옴표 제거
        quotes = ["'", '"', "`"]
        for quote in quotes:
            text = text.replace(quote, "")
        
        return text
    
    def _get_audio_duration(self, audio_path: Path) -> float:
        """오디오 길이 확인"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                str(audio_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            return float(data.get('format', {}).get('duration', 0))
        except:
            return 0.0


if __name__ == "__main__":
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(message)s'
    )
    
    if len(sys.argv) < 5:
        print("사용법: python segment_creator.py <assets_dir> <image> <audio> <text> <output>")
        sys.exit(1)
    
    assets_dir = Path(sys.argv[1])
    image = Path(sys.argv[2])
    audio = Path(sys.argv[3])
    text = sys.argv[4]
    output = Path(sys.argv[5])
    
    creator = SegmentVideoCreator(assets_dir)
    result = creator.create_segment(image, audio, text, output)
    
    if result:
        logger.info(f"✅ 생성 완료: {result}")
        sys.exit(0)
    else:
        logger.error(f"❌ 생성 실패")
        sys.exit(1)
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
자막 오버레이 모듈
FFmpeg를 사용하여 비디오에 자막 적용
"""

import subprocess
import json
from pathlib import Path
from typing import Dict, List, Optional

class SubtitleOverlay:
    """비디오에 자막 오버레이"""
    
    def __init__(self, session_path: Path):
        """
        Args:
            session_path: 세션 폴더 경로 (예: data/test)
        """
        self.session_path = Path(session_path)
        
        # 폴더 설정
        self.audio_dir = self.session_path / "audio"
        self.video_dir = self.session_path / "video"
        
        # 자막 스타일 설정
        self.subtitle_style = {
            "font_family": "Arial",
            "font_size": 26,
            "font_color": "white",
            "outline_color": "black", 
            "outline_width": 3,
            "margin_vertical": 20,
            "alignment": 2  # 하단 중앙
        }
        
        print(f"🎬 자막 오버레이 초기화")
        print(f"📁 세션: {self.session_path.name}")
        print(f"📂 오디오: {self.audio_dir}")
        print(f"📂 비디오: {self.video_dir}")
    
    def apply_subtitles(self, 
                       video_file: str = "no_subtitle_video.mp4",
                       srt_file: Optional[str] = None,
                       output_file: str = "with_subtitle_video.mp4") -> bool:
        """
        비디오에 자막 적용
        
        Args:
            video_file: 원본 비디오 파일명 (기본: no_subtitle_video.mp4)
            srt_file: SRT 자막 파일명 (None이면 자동 탐색)
            output_file: 출력 비디오 파일명 (기본: with_subtitle_video.mp4)
            
        Returns:
            성공 여부
        """
        video_path = self.video_dir / video_file
        output_path = self.video_dir / output_file
        
        # 비디오 파일 확인
        if not video_path.exists():
            print(f"❌ 비디오 파일이 없습니다: {video_path}")
            return False
        
        # SRT 파일 찾기 (audio 폴더에서)
        if srt_file:
            srt_path = self.audio_dir / srt_file
        else:
            # 자동으로 SRT 파일 찾기
            srt_files = list(self.audio_dir.glob("*.srt"))
            if not srt_files:
                print(f"❌ SRT 파일을 찾을 수 없습니다: {self.audio_dir}")
                return False
            
            # merged_audio.srt 우선 선택
            merged_srt = self.audio_dir / "merged_audio.srt"
            if merged_srt.exists():
                srt_path = merged_srt
            else:
                srt_path = srt_files[0]
        
        if not srt_path.exists():
            print(f"❌ 자막 파일이 없습니다: {srt_path}")
            return False
        
        print(f"🎬 자막 적용 시작")
        print(f"📹 비디오: {video_file}")
        print(f"📝 자막: {srt_path.name}")
        print(f"💾 출력: {output_file}")
        
        try:
            # FFmpeg 명령어 구성
            cmd = self._build_ffmpeg_command(video_path, srt_path, output_path)
            
            print(f"🚀 FFmpeg 실행 중...")
            
            # FFmpeg 실행
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=600  # 10분 타임아웃
            )
            
            # 결과 확인
            if output_path.exists():
                size_mb = output_path.stat().st_size / 1024 / 1024
                print(f"✅ 자막 적용 완료!")
                print(f"📊 출력 파일: {size_mb:.1f}MB")
                return True
            else:
                print("❌ 출력 파일이 생성되지 않았습니다.")
                return False
                
        except subprocess.TimeoutExpired:
            print("⏰ FFmpeg 실행 시간 초과 (10분)")
            return False
        except subprocess.CalledProcessError as e:
            print(f"❌ FFmpeg 실행 실패: {e}")
            print(f"📄 에러: {e.stderr[:500]}")  # 에러 메시지 일부만 출력
            return False
        except Exception as e:
            print(f"❌ 예상치 못한 오류: {e}")
            return False
    
    def _build_ffmpeg_command(self, video_path: Path, srt_path: Path, output_path: Path) -> List[str]:
        """FFmpeg 명령어 구성"""
        
        # Windows 경로 처리
        srt_str = str(srt_path).replace('\\', '/').replace(':', '\\:')
        
        # 자막 필터 생성
        subtitle_filter = (
            f"subtitles='{srt_str}'"
            f":force_style='"
            f"FontName={self.subtitle_style['font_family']},"
            f"FontSize={self.subtitle_style['font_size']},"
            f"PrimaryColour=&H{self._color_to_hex(self.subtitle_style['font_color'])},"
            f"OutlineColour=&H{self._color_to_hex(self.subtitle_style['outline_color'])},"
            f"Outline={self.subtitle_style['outline_width']},"
            f"Shadow={self.subtitle_style['outline_width']},"
            f"Alignment={self.subtitle_style['alignment']},"
            f"MarginV={self.subtitle_style['margin_vertical']},"
            f"BorderStyle=1'"
        )
        
        cmd = [
            "ffmpeg",
            "-y",  # 덮어쓰기
            "-i", str(video_path),  # 입력 비디오
            "-vf", subtitle_filter,  # 자막 필터
            "-c:v", "libx264",  # 비디오 코덱
            "-crf", "23",  # 품질
            "-preset", "medium",  # 인코딩 속도
            "-c:a", "copy",  # 오디오는 복사
            "-movflags", "+faststart",  # 웹 최적화
            str(output_path)
        ]
        
        return cmd
    
    def _color_to_hex(self, color_name: str) -> str:
        """색상 이름을 헥사 코드로 변환 (BGR 형식)"""
        color_map = {
            'white': 'FFFFFF',
            'black': '000000',
            'red': '0000FF',  # BGR
            'green': '00FF00',
            'blue': 'FF0000',  # BGR
            'yellow': '00FFFF',
            'cyan': 'FFFF00',
            'magenta': 'FF00FF'
        }
        return color_map.get(color_name.lower(), 'FFFFFF')
    
    def create_srt_from_json(self, json_file: str = "merged_audio_subtitles.json") -> Optional[Path]:
        """JSON 자막을 SRT로 변환"""
        json_path = self.audio_dir / json_file
        
        if not json_path.exists():
            print(f"❌ JSON 파일이 없습니다: {json_path}")
            return None
        
        # SRT 파일 경로
        srt_path = json_path.with_suffix('.srt')
        
        try:
            # JSON 로드
            with open(json_path, 'r', encoding='utf-8') as f:
                subtitle_data = json.load(f)
            
            # SRT 형식으로 변환
            srt_lines = []
            subtitles = subtitle_data.get('subtitles', [])
            
            for i, subtitle in enumerate(subtitles, 1):
                # 번호
                srt_lines.append(str(i))
                
                # 시간
                start_time = self._seconds_to_srt_time(subtitle['start_time'])
                end_time = self._seconds_to_srt_time(subtitle['end_time'])
                srt_lines.append(f"{start_time} --> {end_time}")
                
                # 텍스트
                srt_lines.append(subtitle['text'])
                
                # 빈 줄
                if i < len(subtitles):
                    srt_lines.append("")
            
            # SRT 파일 저장
            with open(srt_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(srt_lines))
            
            print(f"✅ SRT 파일 생성: {srt_path.name}")
            return srt_path
            
        except Exception as e:
            print(f"❌ JSON to SRT 변환 실패: {e}")
            return None
    
    def _seconds_to_srt_time(self, seconds: float) -> str:
        """초를 SRT 시간 형식으로 변환"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millisecs = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millisecs:03d}"
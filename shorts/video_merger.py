"""
비디오 병합 모듈
Intro + Segments 병합 + BGM 추가
"""

import subprocess
import json
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class VideoMerger:
    """비디오 병합 및 BGM 추가"""
    
    # 비디오 설정
    VIDEO_WIDTH = 1080
    VIDEO_HEIGHT = 1920
    FPS = 30
    
    # BGM 설정
    BGM_VOLUME = 0.15  # BGM 볼륨 (15%)
    
    def __init__(self, assets_dir: Path):
        """
        초기화
        
        Args:
            assets_dir: assets 폴더 경로
        """
        self.assets_dir = Path(assets_dir)
        self.intro_audio = self.assets_dir / "intro" / "shorts_intro.mp3"
        self.outro_audio = self.assets_dir / "outro" / "outro_shorts.mp3"
        self.bgm_file = self.assets_dir / "bgm" / "3" / "bgm3.mp3"
        
        logger.info(f"✅ VideoMerger 초기화")
        logger.info(f"   Intro: {self.intro_audio.name if self.intro_audio.exists() else 'None'}")
        logger.info(f"   Outro: {self.outro_audio.name if self.outro_audio.exists() else 'None'}")
        logger.info(f"   BGM: {self.bgm_file.name if self.bgm_file.exists() else 'None'}")
    
    def merge_with_intro_outro(
        self,
        segments: List[Path],
        output: Path,
        temp_dir: Optional[Path] = None
    ) -> Optional[Path]:
        """
        Intro + 세그먼트들 + Outro 병합
        
        Args:
            segments: 세그먼트 비디오 경로 리스트
            output: 출력 비디오 경로
            temp_dir: 임시 파일 디렉토리
            
        Returns:
            병합된 비디오 경로 (실패시 None)
        """
        if not segments:
            logger.error(f"   ❌ 병합할 세그먼트 없음")
            return None
        
        try:
            logger.info(f"   🔗 병합 시작:")
            logger.info(f"      세그먼트: {len(segments)}개")
            
            # 임시 디렉토리 설정
            if temp_dir is None:
                temp_dir = output.parent
            
            # Intro 비디오 생성
            intro_video = None
            if self.intro_audio.exists():
                intro_video = temp_dir / "temp_intro.mp4"
                if not intro_video.exists():
                    logger.info(f"      Intro 비디오 생성 중...")
                    intro_video = self._create_intro_video(intro_video)
            
            # Outro 비디오 생성
            outro_video = None
            if self.outro_audio.exists():
                outro_video = temp_dir / "temp_outro.mp4"
                if not outro_video.exists():
                    logger.info(f"      Outro 비디오 생성 중...")
                    outro_video = self._create_outro_video(outro_video)
            
            # concat 파일 작성
            concat_file = temp_dir / "concat_list.txt"
            
            with open(concat_file, 'w', encoding='utf-8') as f:
                # Intro 추가
                if intro_video and intro_video.exists():
                    unix_path = str(intro_video.resolve()).replace('\\', '/')
                    f.write(f"file '{unix_path}'\n")
                    logger.info(f"      ✅ Intro 추가")
                
                # 세그먼트 추가
                for i, segment in enumerate(segments, 1):
                    if segment.exists():
                        unix_path = str(segment.resolve()).replace('\\', '/')
                        f.write(f"file '{unix_path}'\n")
                    else:
                        logger.warning(f"      ⚠️ 세그먼트 {i} 없음: {segment.name}")
                
                # Outro 추가
                if outro_video and outro_video.exists():
                    unix_path = str(outro_video.resolve()).replace('\\', '/')
                    f.write(f"file '{unix_path}'\n")
                    logger.info(f"      ✅ Outro 추가")
            
            # FFmpeg concat (첨부 코드 1244줄 참고)
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                str(output)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            # 정리
            concat_file.unlink(missing_ok=True)
            if intro_video and intro_video != self.intro_audio:
                intro_video.unlink(missing_ok=True)
            if outro_video and outro_video != self.outro_audio:
                outro_video.unlink(missing_ok=True)
            
            if output.exists():
                file_size_mb = output.stat().st_size / (1024 * 1024)
                duration = self._get_video_duration(output)
                logger.info(f"      ✅ 병합 완료: {duration:.1f}초, {file_size_mb:.1f}MB")
                return output
            else:
                logger.error(f"      ❌ 병합 실패")
                if result.stderr:
                    logger.error(f"         {result.stderr[-300:]}")
                return None
            
        except subprocess.TimeoutExpired:
            logger.error(f"   ⏰ 병합 타임아웃 (120초)")
            return None
        except Exception as e:
            logger.error(f"   ❌ 병합 오류: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def add_bgm(
        self,
        video: Path,
        output: Path
    ) -> Optional[Path]:
        """
        BGM 추가 (첨부 코드 961줄 create_final_video 참고)
        
        Args:
            video: 입력 비디오
            output: 출력 비디오
            
        Returns:
            BGM이 추가된 비디오 경로 (실패시 None)
        """
        if not self.bgm_file.exists():
            logger.warning(f"   ⚠️ BGM 파일 없음: {self.bgm_file}")
            # BGM 없이 복사
            try:
                import shutil
                shutil.copy2(video, output)
                return output
            except:
                return None
        
        try:
            logger.info(f"   🎵 BGM 추가 중...")
            logger.info(f"      BGM: {self.bgm_file.name}")
            logger.info(f"      볼륨: {int(self.BGM_VOLUME * 100)}%")
            
            # FFmpeg 필터: 원본 오디오 + BGM 믹싱
            # 첨부 코드 1012줄 참고
            cmd = [
                'ffmpeg', '-y',
                '-i', str(video),
                '-i', str(self.bgm_file),
                '-filter_complex',
                f'[1:a]volume={self.BGM_VOLUME}[bgm];'
                f'[0:a][bgm]amix=inputs=2:duration=first[aout]',
                '-map', '0:v',
                '-map', '[aout]',
                '-c:v', 'copy',
                '-c:a', 'aac',
                str(output)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if output.exists():
                file_size_mb = output.stat().st_size / (1024 * 1024)
                duration = self._get_video_duration(output)
                logger.info(f"      ✅ BGM 추가 완료: {duration:.1f}초, {file_size_mb:.1f}MB")
                return output
            else:
                logger.error(f"      ❌ BGM 추가 실패")
                if result.stderr:
                    logger.error(f"         {result.stderr[-300:]}")
                return None
            
        except subprocess.TimeoutExpired:
            logger.error(f"   ⏰ BGM 추가 타임아웃 (120초)")
            return None
        except Exception as e:
            logger.error(f"   ❌ BGM 추가 오류: {e}")
            return None
    
    def _create_intro_video(self, output: Path) -> Optional[Path]:
        """
        Intro 오디오로 비디오 생성 (검정 배경)
        
        Args:
            output: 출력 비디오 경로
            
        Returns:
            생성된 비디오 경로 (실패시 None)
        """
        try:
            # Intro 오디오 길이 확인
            duration = self._get_audio_duration(self.intro_audio)
            
            if duration <= 0:
                logger.warning(f"      ⚠️ Intro 오디오 길이가 0")
                return None
            
            # 검정 화면 + 오디오
            cmd = [
                'ffmpeg', '-y',
                '-f', 'lavfi',
                '-i', f'color=c=black:s={self.VIDEO_WIDTH}x{self.VIDEO_HEIGHT}:'
                      f'd={duration}:r={self.FPS}',
                '-i', str(self.intro_audio),
                '-c:v', 'libx264',
                '-c:a', 'aac',
                '-pix_fmt', 'yuv420p',
                '-shortest',
                str(output)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if output.exists():
                return output
            else:
                return None
            
        except Exception as e:
            logger.warning(f"      Intro 비디오 생성 실패: {e}")
            return None
    
    def _create_outro_video(self, output: Path) -> Optional[Path]:
        """
        Outro 오디오로 비디오 생성 (검정 배경)
        
        Args:
            output: 출력 비디오 경로
            
        Returns:
            생성된 비디오 경로 (실패시 None)
        """
        try:
            # Outro 오디오 길이 확인
            duration = self._get_audio_duration(self.outro_audio)
            
            if duration <= 0:
                logger.warning(f"      ⚠️ Outro 오디오 길이가 0")
                return None
            
            # 검정 화면 + 오디오
            cmd = [
                'ffmpeg', '-y',
                '-f', 'lavfi',
                '-i', f'color=c=black:s={self.VIDEO_WIDTH}x{self.VIDEO_HEIGHT}:'
                      f'd={duration}:r={self.FPS}',
                '-i', str(self.outro_audio),
                '-c:v', 'libx264',
                '-c:a', 'aac',
                '-pix_fmt', 'yuv420p',
                '-shortest',
                str(output)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if output.exists():
                return output
            else:
                return None
            
        except Exception as e:
            logger.warning(f"      Outro 비디오 생성 실패: {e}")
            return None
    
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
    
    def _get_video_duration(self, video_path: Path) -> float:
        """비디오 길이 확인 (첨부 코드 1297줄 참고)"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                str(video_path)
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
    
    if len(sys.argv) < 4:
        print("사용법: python video_merger.py <assets_dir> <segment1> <segment2> ... <output>")
        sys.exit(1)
    
    assets_dir = Path(sys.argv[1])
    segments = [Path(p) for p in sys.argv[2:-1]]
    output = Path(sys.argv[-1])
    
    merger = VideoMerger(assets_dir)
    
    # 병합
    merged = merger.merge_with_intro(segments, output.parent / "temp_merged.mp4")
    
    if merged:
        # BGM 추가
        final = merger.add_bgm(merged, output)
        
        if final:
            logger.info(f"✅ 완료: {final}")
            sys.exit(0)
    
    logger.error(f"❌ 실패")
    sys.exit(1)
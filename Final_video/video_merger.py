"""
영상 결합 모듈 (영어 단일 언어 버전 + 연속 BGM 적용)
- 순서: 인트로(10초) → 전환1(5초) → 자막O(5분) → 전환2(5초) → 따라하기(5분) → 전환3(5초) → 자막X(5분) → 아웃트로(5초)
- BGM 적용: 
  * **연속 재생**: bgm1 → bgm2 → bgm3 → bgm4 → bgm1 → ... (전체 영상 길이만큼)
  * **모든 영상 구간에 BGM 적용** (인트로, 전환, 본편, 아웃트로 모두)
  * 각 영상에 해당하는 BGM 구간을 잘라서 적용
- 타임스탬프 정보 수집 및 저장
- BGM 라이선스 정보 수집
"""

import os
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VideoMerger:
    def __init__(self, session_dir: str):
        self.session_dir = Path(session_dir)
        self.video_dir = self.session_dir / "video"
        self.assets_dir = Path("assets")
        self.bgm_dir = self.assets_dir / "bgm"
        
        # 사용된 BGM 추적 (메타데이터용)
        self.used_bgm_numbers = set()
        
        # 세션 정보 로드
        self.session_info = self._load_session_info()
        
    def _load_session_info(self) -> Dict:
        """세션 정보 로드"""
        session_info_file = self.session_dir / "session_info.json"
        if session_info_file.exists():
            with open(session_info_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        # topic_info.yaml 시도
        topic_file = self.session_dir / "topic_info.yaml"
        if topic_file.exists():
            import yaml
            with open(topic_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        
        return {}
    
    def _get_video_info(self, video_path: Path) -> Dict:
        """비디오 파일의 상세 정보 가져오기"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_streams',
                '-show_format',
                str(video_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='ignore')
            if result.returncode == 0 and result.stdout:
                return json.loads(result.stdout)
            return {}
        except Exception as e:
            logger.error(f"Error getting video info for {video_path.name}: {e}")
            return {}
    
    def _get_video_duration(self, video_path: Path) -> float:
        """비디오 파일의 길이(초)를 반환"""
        try:
            if not video_path.exists():
                logger.error(f"Video file not found: {video_path}")
                return 0.0
            
            info = self._get_video_info(video_path)
            if info and 'format' in info:
                duration = float(info['format'].get('duration', 0))
                logger.info(f"📏 Duration of {video_path.name}: {duration:.2f} seconds")
                return duration
            else:
                logger.warning(f"Could not get duration info for {video_path.name}")
                return 0.0
        except Exception as e:
            logger.error(f"Error getting duration for {video_path.name}: {e}")
            return 0.0
    
    def _check_audio_stream(self, video_path: Path) -> bool:
        """비디오 파일에 오디오 스트림이 있는지 확인"""
        info = self._get_video_info(video_path)
        if info:
            streams = info.get('streams', [])
            audio_streams = [s for s in streams if s.get('codec_type') == 'audio']
            if audio_streams:
                logger.info(f"✅ Audio found in {video_path.name}: {audio_streams[0].get('codec_name')} @ {audio_streams[0].get('sample_rate')}Hz")
                return True
            else:
                logger.warning(f"⚠ No audio stream in {video_path.name}")
        return False
    
    def _get_bgm_path(self, bgm_number: int) -> Optional[Path]:
        """BGM 파일 경로 반환"""
        bgm_path = self.bgm_dir / str(bgm_number) / f"bgm{bgm_number}.mp3"
        if bgm_path.exists():
            return bgm_path
        else:
            logger.warning(f"BGM not found: {bgm_path}")
            return None
    
    def _create_continuous_bgm(self, total_duration: float, output_path: Path) -> bool:
        """전체 영상 길이에 맞춰 BGM 1→2→3→4 순환하는 오디오 파일 생성
        
        Args:
            total_duration: 전체 영상 길이 (초)
            output_path: 출력 오디오 파일 경로
            
        Returns:
            성공 여부
        """
        try:
            # BGM 1, 2, 3, 4 순서로
            bgm_sequence = [1, 2, 3, 4]
            
            # BGM 파일들 가져오기
            bgm_files = []
            for bgm_num in bgm_sequence:
                bgm_path = self._get_bgm_path(bgm_num)
                if bgm_path:
                    bgm_files.append(bgm_path)
                    self.used_bgm_numbers.add(bgm_num)
            
            if not bgm_files:
                logger.error("No BGM files found")
                return False
            
            logger.info(f"🎵 Creating continuous BGM: bgm1→bgm2→bgm3→bgm4 for {total_duration:.1f}s")
            
            # concat 파일 생성
            concat_file = output_path.parent / f"bgm_concat_{output_path.stem}.txt"
            
            # BGM 총 길이 계산
            total_bgm_duration = 0
            bgm_durations = []
            for bgm_file in bgm_files:
                bgm_info = self._get_video_info(bgm_file)
                if bgm_info and 'format' in bgm_info:
                    bgm_duration = float(bgm_info['format'].get('duration', 0))
                    bgm_durations.append(bgm_duration)
                    total_bgm_duration += bgm_duration
                    logger.info(f"   - {bgm_file.parent.name}/{bgm_file.name}: {bgm_duration:.1f}s")
            
            # 필요한 반복 횟수 계산 (여유있게 +2)
            repeat_count = int(total_duration / total_bgm_duration) + 2 if total_bgm_duration > 0 else 2
            logger.info(f"   - Total BGM cycle: {total_bgm_duration:.1f}s, repeating {repeat_count} times")
            
            # concat 파일 작성 (순환 반복)
            with open(concat_file, 'w', encoding='utf-8') as f:
                for _ in range(repeat_count):
                    for bgm_file in bgm_files:
                        f.write(f"file '{str(bgm_file.absolute()).replace(chr(92), '/')}'\n")
            
            # concat으로 이어붙인 후 길이 자르기
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-t', str(total_duration),
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '48000',
                '-ac', '2',
                '-y',
                str(output_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # concat 파일 정리
            try:
                concat_file.unlink()
            except:
                pass
            
            if result.returncode == 0:
                logger.info(f"✅ Created continuous BGM: {output_path.name}")
                return True
            else:
                logger.error(f"BGM creation failed: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Error creating continuous BGM: {e}")
            return False
    
    def _extract_bgm_segment(self, full_bgm_path: Path, start_time: float, duration: float, output_path: Path) -> bool:
        """전체 BGM에서 특정 구간 추출
        
        Args:
            full_bgm_path: 전체 BGM 파일 경로
            start_time: 시작 시간 (초)
            duration: 구간 길이 (초)
            output_path: 출력 파일 경로
            
        Returns:
            성공 여부
        """
        try:
            cmd = [
                'ffmpeg',
                '-i', str(full_bgm_path),
                '-ss', str(start_time),
                '-t', str(duration),
                '-c', 'copy',
                '-y',
                str(output_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"   ✂️ Extracted BGM segment: {start_time:.1f}s - {start_time+duration:.1f}s")
                return True
            else:
                logger.error(f"BGM segment extraction failed: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Error extracting BGM segment: {e}")
            return False
    
    def _normalize_video(self, input_path: Path, output_path: Path) -> bool:
        """비디오를 표준 형식으로 변환 (H.264 + AAC) - BGM 없이 + 음량 정규화"""
        logger.info(f"Normalizing video (no BGM): {input_path.name}")
        
        # 원본 파일 정보 확인
        info = self._get_video_info(input_path)
        has_audio = any(s.get('codec_type') == 'audio' for s in info.get('streams', []))
        
        if has_audio:
            # 음량 정규화 추가
            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '48000',
                '-ac', '2',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-y',
                str(output_path)
            ]
        else:
            # 무음 오디오 트랙 추가
            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-f', 'lavfi',
                '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000',
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '48000',
                '-ac', '2',
                '-shortest',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-y',
                str(output_path)
            ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            logger.info(f"✅ Normalized (no BGM): {output_path.name}")
            return True
        else:
            logger.error(f"Normalization failed: {result.stderr}")
            return False
    
    def _normalize_video_with_bgm_segment(self, input_path: Path, output_path: Path, bgm_segment_path: Path) -> bool:
        """비디오를 표준 형식으로 변환하고 BGM 구간 믹싱
        
        Args:
            input_path: 원본 비디오 경로
            output_path: 출력 비디오 경로
            bgm_segment_path: 해당 구간의 BGM 파일
        """
        logger.info(f"Normalizing with BGM segment: {input_path.name}")
        
        # 원본 오디오 확인
        info = self._get_video_info(input_path)
        has_audio = any(s.get('codec_type') == 'audio' for s in info.get('streams', []))
        
        if has_audio:
            # 원본 오디오 + BGM 믹싱
            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-i', str(bgm_segment_path),
                '-filter_complex',
                '[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,volume=1.0[voice];'
                '[1:a]volume=0.4[bgm];'
                '[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]',
                '-map', '0:v',
                '-map', '[aout]',
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '48000',
                '-ac', '2',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-shortest',
                '-y',
                str(output_path)
            ]
        else:
            # 원본 오디오 없음 -> BGM만
            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-i', str(bgm_segment_path),
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-map', '0:v',
                '-map', '1:a',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-ar', '48000',
                '-ac', '2',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-shortest',
                '-y',
                str(output_path)
            ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            logger.info(f"✅ Normalized with BGM segment: {output_path.name}")
            return True
        else:
            logger.error(f"Normalization with BGM failed: {result.stderr}")
            return False
    
    
    def merge_videos(self) -> Optional[str]:
        """메인 영상 병합 함수 - 연속 BGM 방식"""
        logger.info("\n" + "="*60)
        logger.info("Starting video merge process with CONTINUOUS BGM")
        logger.info("="*60)
        
        # 임시 디렉토리 생성
        temp_dir = self.video_dir / "temp"
        temp_dir.mkdir(exist_ok=True)
        
        # 입력 영상 파일들
        intro_video = self.assets_dir / "intro" / "intro.mp4"
        transition1_video = self.assets_dir / "transition" / "transition1.mp4"
        with_subtitle_video = self.video_dir / "with_subtitle_video.mp4"
        transition2_video = self.assets_dir / "transition" / "transition2.mp4"
        repeat_video = self.video_dir / "repeat_with_subtitle.mp4"
        transition3_video = self.assets_dir / "transition" / "transition3.mp4"
        no_subtitle_video = self.video_dir / "no_subtitle_video.mp4"
        outro_video = self.assets_dir / "outro" / "outtro.mp4"  # 철자 주의: outtro
        
        # 출력 파일
        output_video = self.video_dir / "final.mp4"
        
        # 따라하기 영상 확인
        has_repeat_video = repeat_video.exists()
        logger.info(f"🎹 따라하기 영상 상태: {'있음' if has_repeat_video else '없음'}")
        
        # 타임스탬프 수집
        timestamps_data = []
        cumulative_time = 0.0
        
        logger.info("\n🔊 Checking videos and collecting timestamps...")
        
        # 영상 시퀀스 구성 (타입, 경로, BGM 필요 여부, 길이)
        video_sequence = []
        
        # 1. 인트로 (BGM 적용)
        if intro_video.exists():
            duration = self._get_video_duration(intro_video)
            if duration > 0:
                timestamps_data.append({
                    'type': 'intro',
                    'start_time': cumulative_time,
                    'duration': duration,
                    'label': 'Intro'
                })
                video_sequence.append(('intro', intro_video, True, duration))
                cumulative_time += duration
            else:
                logger.warning(f"Skipping intro - duration is 0")
        
        # 2. 전환1 (BGM 적용)
        if transition1_video.exists():
            duration = self._get_video_duration(transition1_video)
            if duration > 0:
                video_sequence.append(('transition1', transition1_video, True, duration))
                cumulative_time += duration
            else:
                logger.warning(f"Skipping transition1 - duration is 0")
        
        if has_repeat_video:
            logger.info("🎬 구성: 인트로 → 전환1 → 자막O → 전환2 → 따라하기 → 전환3 → 자막X → 아웃트로")
            
            # 3. 자막O (BGM 필요)
            if with_subtitle_video.exists():
                duration = self._get_video_duration(with_subtitle_video)
                if duration > 0:
                    timestamps_data.append({
                        'type': 'with_subtitle',
                        'start_time': cumulative_time,
                        'duration': duration,
                        'label': 'Check With Subtitles'
                    })
                    video_sequence.append(('with_subtitle', with_subtitle_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping with_subtitle - duration is 0")
            
            # 4. 전환2 (BGM 적용)
            if transition2_video.exists():
                duration = self._get_video_duration(transition2_video)
                if duration > 0:
                    video_sequence.append(('transition2', transition2_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping transition2 - duration is 0")
            
            # 5. 따라하기 (BGM 필요)
            if repeat_video.exists():
                duration = self._get_video_duration(repeat_video)
                if duration > 0:
                    timestamps_data.append({
                        'type': 'repeat',
                        'start_time': cumulative_time,
                        'duration': duration,
                        'label': 'Repeat After Me'
                    })
                    video_sequence.append(('repeat', repeat_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping repeat - duration is 0")
            
            # 6. 전환3 (BGM 적용)
            if transition3_video.exists():
                duration = self._get_video_duration(transition3_video)
                if duration > 0:
                    video_sequence.append(('transition3', transition3_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping transition3 - duration is 0")
            
            # 7. 자막X (BGM 필요)
            if no_subtitle_video.exists():
                duration = self._get_video_duration(no_subtitle_video)
                if duration > 0:
                    timestamps_data.append({
                        'type': 'no_subtitle',
                        'start_time': cumulative_time,
                        'duration': duration,
                        'label': 'Listen Without Subtitles'
                    })
                    video_sequence.append(('no_subtitle', no_subtitle_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping no_subtitle - duration is 0")
        else:
            logger.info("🎬 구성: 인트로 → 전환1 → 자막O → 전환2 → 자막X → 아웃트로")
            
            # 3. 자막O (BGM 필요)
            if with_subtitle_video.exists():
                duration = self._get_video_duration(with_subtitle_video)
                if duration > 0:
                    timestamps_data.append({
                        'type': 'with_subtitle',
                        'start_time': cumulative_time,
                        'duration': duration,
                        'label': 'Check With Subtitles'
                    })
                    video_sequence.append(('with_subtitle', with_subtitle_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping with_subtitle - duration is 0")
            
            # 4. 전환2 (BGM 적용)
            if transition2_video.exists():
                duration = self._get_video_duration(transition2_video)
                if duration > 0:
                    video_sequence.append(('transition2', transition2_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping transition2 - duration is 0")
            
            # 5. 자막X (BGM 필요)
            if no_subtitle_video.exists():
                duration = self._get_video_duration(no_subtitle_video)
                if duration > 0:
                    timestamps_data.append({
                        'type': 'no_subtitle',
                        'start_time': cumulative_time,
                        'duration': duration,
                        'label': 'Listen Without Subtitles'
                    })
                    video_sequence.append(('no_subtitle', no_subtitle_video, True, duration))
                    cumulative_time += duration
                else:
                    logger.warning(f"Skipping no_subtitle - duration is 0")
        
        # 8. 아웃트로 (BGM 적용)
        if outro_video.exists():
            duration = self._get_video_duration(outro_video)
            if duration > 0:
                timestamps_data.append({
                    'type': 'outro',
                    'start_time': cumulative_time,
                    'duration': duration,
                    'label': 'Outro'
                })
                video_sequence.append(('outro', outro_video, True, duration))
                cumulative_time += duration
            else:
                logger.warning(f"Skipping outro - duration is 0")
        
        # 타임스탬프 저장
        timestamp_file = self.session_dir / "timestamps.json"
        with open(timestamp_file, 'w', encoding='utf-8') as f:
            json.dump({
                'total_duration': cumulative_time,
                'timestamps': timestamps_data,
                'has_repeat': has_repeat_video,
                'created_at': datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)
        
        logger.info(f"💾 Saved timestamp data")
        logger.info(f"🔊 Total video duration: {cumulative_time:.2f} seconds ({cumulative_time/60:.1f} minutes)")
        
        # 총 길이 검증
        if cumulative_time <= 0:
            logger.error("Total video duration is 0! Check if video files exist and are valid.")
            logger.error(f"Video directory: {self.video_dir}")
            logger.error(f"Files status:")
            for name, path, _, _ in [
                ('intro', intro_video, False, 0),
                ('transition1', transition1_video, False, 0),
                ('with_subtitle', with_subtitle_video, True, 0),
                ('transition2', transition2_video, False, 0),
                ('no_subtitle', no_subtitle_video, True, 0),
                ('outro', outro_video, False, 0)
            ]:
                logger.error(f"  - {name}: exists={path.exists()}, path={path}")
            return None
        
        # ========== 연속 BGM 생성 (전체 영상 길이) ==========
        logger.info("\n🎵 Creating continuous BGM for entire video...")
        full_bgm_path = temp_dir / "full_bgm.aac"
        
        if not self._create_continuous_bgm(cumulative_time, full_bgm_path):
            logger.error("Failed to create continuous BGM")
            return None
        
        # ========== 비디오 정규화 (BGM 구간별로 적용) ==========
        logger.info("\n🔧 Normalizing videos with BGM segments...")
        normalized_videos = []
        bgm_start_time = 0.0
        
        for idx, (name, video_path, needs_bgm, duration) in enumerate(video_sequence):
            if video_path.exists():
                normalized_path = temp_dir / f"normalized_{idx:02d}_{name}.mp4"
                
                if needs_bgm:
                    # BGM 구간 추출
                    bgm_segment_path = temp_dir / f"bgm_segment_{idx:02d}.aac"
                    if self._extract_bgm_segment(full_bgm_path, bgm_start_time, duration, bgm_segment_path):
                        # BGM 포함 정규화
                        success = self._normalize_video_with_bgm_segment(video_path, normalized_path, bgm_segment_path)
                        # 임시 BGM 구간 파일 삭제
                        try:
                            bgm_segment_path.unlink()
                        except:
                            pass
                    else:
                        logger.error(f"Failed to extract BGM segment for {name}")
                        return None
                else:
                    # BGM 없이 정규화
                    success = self._normalize_video(video_path, normalized_path)
                
                if success:
                    normalized_videos.append(normalized_path)
                    self._check_audio_stream(normalized_path)
                else:
                    logger.error(f"Failed to normalize {name}")
                    return None
                
                # BGM 시작 시간 업데이트
                bgm_start_time += duration
        
        if not normalized_videos:
            logger.error("No videos to merge")
            return None
        
        
        try:
            # concat 파일 생성
            concat_file = temp_dir / "concat_list.txt"
            with open(concat_file, 'w', encoding='utf-8') as f:
                for video in normalized_videos:
                    video_path = str(video.absolute()).replace('\\', '/')
                    f.write(f"file '{video_path}'\n")
            
            logger.info(f"\n🎬 Merging {len(normalized_videos)} normalized videos...")
            
            # concat demuxer 사용
            cmd = [
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                '-y',
                str(output_video)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                logger.warning("Concat with copy failed, trying with re-encoding...")
                
                cmd = [
                    'ffmpeg',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', str(concat_file),
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-crf', '23',
                    '-c:a', 'aac',
                    '-b:a', '192k',
                    '-ar', '48000',
                    '-ac', '2',
                    '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart',
                    '-y',
                    str(output_video)
                ]
                
                result = subprocess.run(cmd, capture_output=True, text=True)
                
                if result.returncode != 0:
                    logger.error(f"All merge methods failed: {result.stderr}")
                    return None
            
            # 최종 비디오 검증
            logger.info("\n✅ Verifying final video...")
            if not self._verify_final_video(output_video):
                logger.error(f"Final video verification failed")
                return None
            
            # 임시 파일 정리
            for temp_file in temp_dir.glob("*.mp4"):
                temp_file.unlink()
            for temp_file in temp_dir.glob("*.aac"):
                temp_file.unlink()
            concat_file.unlink()
            
            logger.info(f"✅ Successfully created final video: {output_video}")
            return str(output_video)
            
        except Exception as e:
            logger.error(f"Error merging videos: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _verify_final_video(self, video_path: Path) -> bool:
        """최종 비디오 파일 상세 검증"""
        try:
            info = self._get_video_info(video_path)
            
            if not info or not info.get('streams'):
                logger.error("No stream information found")
                return False
            
            # 비디오/오디오 스트림 확인
            video_streams = [s for s in info['streams'] if s.get('codec_type') == 'video']
            audio_streams = [s for s in info['streams'] if s.get('codec_type') == 'audio']
            
            if not video_streams:
                logger.error("No video stream found")
                return False
            
            if not audio_streams:
                logger.error("⚠ No audio stream found in final video!")
                return False
            
            # 상세 정보 출력
            video = video_streams[0]
            audio = audio_streams[0]
            
            logger.info(f"🎹 Video: {video.get('codec_name')} {video.get('width')}x{video.get('height')} @ {video.get('r_frame_rate')} fps")
            logger.info(f"🔊 Audio: {audio.get('codec_name')} {audio.get('channels')}ch @ {audio.get('sample_rate')} Hz")
            
            # 파일 크기 확인
            file_size = video_path.stat().st_size / (1024 * 1024)  # MB
            duration = float(info.get('format', {}).get('duration', 0))
            
            logger.info(f"📄 File size: {file_size:.2f} MB")
            logger.info(f"⏱️ Duration: {duration:.2f} seconds ({duration/60:.1f} minutes)")
            
            return True
            
        except Exception as e:
            logger.error(f"Error verifying video: {e}")
            return False


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        session_dir = sys.argv[1]
    else:
        # 기본값: 가장 최근 세션
        data_dir = Path("data")
        sessions = sorted([d for d in data_dir.iterdir() if d.is_dir() and d.name != '.gitkeep'])
        if sessions:
            session_dir = str(sessions[-1])
        else:
            print("No session found in data directory")
            sys.exit(1)
    
    merger = VideoMerger(session_dir)
    
    print("\n" + "="*60)
    print("YouTube 영어 교육 콘텐츠 - 최종 영상 생성 (연속 BGM)")
    print("="*60)
    
    # 비디오 병합 실행
    result = merger.merge_videos()
    
    if result:
        print(f"\n✅ 최종 영상 생성 완료: {result}")
        print(f"🎵 BGM 적용됨: BGM 1→2→3→4 순환")
    else:
        print(f"\n❌ 영상 생성 실패")
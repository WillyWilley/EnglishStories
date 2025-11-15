#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
통합 YouTube 영어 콘텐츠 제작 파이프라인

실행 순서:
- Step 0: 자막없는 영상 생성 (이미지 + Scene별 오디오)
- Step 1: 자막있는 영상 생성 (Whisper + FFmpeg 자막 오버레이)
- Step 2: 따라하기 영상 생성 (세그먼트 생성 + 병합)
- Step 3: 최종 영상 병합 (인트로 + 자막O + 따라하기 + 자막X + 아웃트로 + BGM)
- Step 4: 썸네일 추출 (PowerPoint → JPG)
- Step 5: 메타데이터 생성 (제목, 설명, 태그, 타임스탬프, BGM 크레딧)
- Step 6: 영어 자막 생성 (Whisper large-v3로 final.mp4에서 자막 추출)
- Step 7: 다국어 자막 번역 (GPT-4o-mini로 9개 언어 번역)
- Step 8: 다국어 메타데이터 생성 (각 언어별 YouTube 업로드 메타데이터)

사용법:
    python integrated_pipeline.py                      # 대화형 모드
    python integrated_pipeline.py --project test       # 특정 프로젝트
    python integrated_pipeline.py --project test --tasks 0,1,2  # 특정 작업만
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import Optional, Dict, List
from datetime import datetime
from colorama import Fore, Style, init

# 컬러 출력 초기화
init(autoreset=True)

# 로깅 설정
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'integrated_pipeline.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class IntegratedContentPipeline:
    """YouTube 콘텐츠 제작 통합 파이프라인"""
    
    def __init__(self, session_path: Path, 
                 overwrite_no_subtitle: bool = False,
                 overwrite_with_subtitle: bool = False,
                 overwrite_repeat: bool = False,
                 overwrite_final: bool = False,
                 overwrite_thumbnail: bool = False,
                 overwrite_metadata: bool = False,
                 overwrite_english_subtitle: bool = False,
                 overwrite_translated_subtitles: bool = False,
                 overwrite_multilingual_metadata: bool = False):
        """
        초기화
        
        Args:
            session_path: 세션 데이터 경로
            overwrite_no_subtitle: 자막없는 영상 덮어쓰기
            overwrite_with_subtitle: 자막있는 영상 덮어쓰기
            overwrite_repeat: 따라하기 영상 덮어쓰기
            overwrite_final: 최종 영상 덮어쓰기
            overwrite_thumbnail: 썸네일 덮어쓰기
            overwrite_metadata: 메타데이터 덮어쓰기
            overwrite_english_subtitle: 영어 자막 덮어쓰기
            overwrite_translated_subtitles: 번역된 자막 덮어쓰기
            overwrite_multilingual_metadata: 다국어 메타데이터 덮어쓰기
        """
        self.session_path = Path(session_path)
        self.overwrite_no_subtitle = overwrite_no_subtitle
        self.overwrite_with_subtitle = overwrite_with_subtitle
        self.overwrite_repeat = overwrite_repeat
        self.overwrite_final = overwrite_final
        self.overwrite_thumbnail = overwrite_thumbnail
        self.overwrite_metadata = overwrite_metadata
        self.overwrite_english_subtitle = overwrite_english_subtitle
        self.overwrite_translated_subtitles = overwrite_translated_subtitles
        self.overwrite_multilingual_metadata = overwrite_multilingual_metadata
        
        # 각 단계의 결과 저장
        self.results = {
            'no_subtitle_video': False,
            'with_subtitle_video': False,
            'repeat_video': False,
            'final_video': False,
            'thumbnail': False,
            'metadata': False,
            'english_subtitle': False,
            'translated_subtitles': False,
            'multilingual_metadata': False
        }
        
        # 실행 시간 추적
        self.start_time = None
        self.step_times = {}
    
    def _print_header(self, title: str):
        """헤더 출력"""
        print(f"\n{Fore.CYAN}{'='*70}")
        print(f"{Fore.CYAN}{title:^70}")
        print(f"{Fore.CYAN}{'='*70}\n")
    
    def _print_step(self, step_num: int, step_name: str):
        """단계 헤더 출력"""
        print(f"\n{Fore.YELLOW}{'─'*70}")
        print(f"{Fore.YELLOW}Step {step_num}: {step_name}")
        print(f"{Fore.YELLOW}{'─'*70}\n")
    
    def _print_result(self, step_name: str, success: bool, elapsed_time: float):
        """단계 결과 출력"""
        status = f"{Fore.GREEN}✅ SUCCESS" if success else f"{Fore.RED}❌ FAILED"
        print(f"\n{status} - {step_name} ({elapsed_time:.1f}s)")
    
    def verify_session(self) -> bool:
        """세션 경로 및 필수 파일 확인"""
        logger.info(f"세션 확인 중: {self.session_path}")
        
        if not self.session_path.exists():
            logger.error(f"세션 경로가 존재하지 않습니다: {self.session_path}")
            return False
        
        # script.json 확인 (필수)
        script_path = self.session_path / "script.json"
        if not script_path.exists():
            logger.error(f"script.json이 존재하지 않습니다: {script_path}")
            logger.error("유효한 프로젝트가 아닙니다")
            return False
        
        logger.info(f"✅ script.json 확인 완료")
        
        # 필수 디렉토리 생성 (없으면 자동 생성)
        for dir_name in ['images', 'audio', 'video', 'subtitles']:
            dir_path = self.session_path / dir_name
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"   📁 {dir_name} 디렉토리 준비 완료")
        
        logger.info(f"✅ 세션 확인 완료: {self.session_path.name}")
        return True
    
    def step0_create_no_subtitle_video(self) -> bool:
        """Step 0: 자막없는 영상 생성"""
        step_name = "자막없는 영상 생성"
        self._print_step(0, step_name)
        
        # 기존 영상 확인
        video_path = self.session_path / "video" / "no_subtitle_video.mp4"
        if video_path.exists():
            if not self.overwrite_no_subtitle:
                logger.info(f"✅ 자막없는 영상이 이미 존재합니다: {video_path.name}")
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"⏭️  자막없는 영상 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 영상을 삭제하고 다시 생성합니다...")
                try:
                    video_path.unlink()
                    logger.info(f"   삭제 완료: {video_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # NO_SUB_VIDEO 모듈 경로 추가
            no_sub_video_dir = Path(__file__).parent / 'NO_SUB_VIDEO'
            if str(no_sub_video_dir) not in sys.path:
                sys.path.insert(0, str(no_sub_video_dir))
            
            from tts_generator import TTSGenerator
            from image_processor import ImageProcessor  
            from video_creator import VideoCreator
            
            logger.info(f"자막없는 영상 생성을 시작합니다...")
            
            # 필요한 경로 설정
            script_path = self.session_path / 'script.json'
            images_dir = self.session_path / 'images'
            audio_dir = self.session_path / 'audio'
            video_dir = self.session_path / 'video'
            
            # Step 0-1: 이미지 확인
            logger.info("  🖼️ 이미지 확인 중...")
            image_processor = ImageProcessor(
                images_dir=images_dir,
                session_path=self.session_path
            )
            image_result = image_processor.process_all_images()
            
            if image_result['stats']['total_processed'] == 0:
                logger.error("  ❌ 처리된 이미지가 없습니다")
                return False
            
            logger.info(f"  ✅ 이미지 확인 완료: {image_result['stats']['total_processed']}개")
            
            # Step 0-2: 오디오 생성
            logger.info("  🎤 오디오 생성 중 (Scene별 다른 음성)...")
            
            # 기존 병합 오디오 확인
            merged_audio = audio_dir / "merged_audio.mp3"
            if merged_audio.exists() and not self.overwrite_no_subtitle:
                logger.info(f"  ℹ️ 기존 오디오 사용: {merged_audio.name}")
                audio_result = {'success': True}
            else:
                tts_generator = TTSGenerator(
                    session_path=self.session_path,
                    script_path=script_path,
                    output_dir=audio_dir
                )
                audio_result = tts_generator.generate_audio()
            
            if not audio_result.get('success'):
                logger.error("  ❌ 오디오 생성 실패")
                return False
            
            logger.info(f"  ✅ 오디오 생성 완료")
            
            # Step 0-3: 비디오 생성
            logger.info("  🎬 비디오 생성 중...")
            video_creator = VideoCreator(
                session_path=self.session_path,
                images_dir=images_dir,
                audio_dir=audio_dir,
                output_dir=video_dir
            )
            video_result = video_creator.create_video()
            
            success = video_result.get('status') == 'completed'
            
            if success:
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                duration = video_result.get('duration', 0)
                logger.info(f"✅ 자막없는 영상 생성 완료")
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"   길이: {duration:.1f}초")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 자막없는 영상 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step1_create_with_subtitle_video(self) -> bool:
        """Step 1: 자막있는 영상 생성 (Whisper + 자막 오버레이)"""
        step_name = "자막있는 영상 생성"
        self._print_step(1, step_name)
        
        # 기존 영상 확인
        video_path = self.session_path / "video" / "with_subtitle_video.mp4"
        if video_path.exists():
            if not self.overwrite_with_subtitle:
                logger.info(f"✅ 자막있는 영상이 이미 존재합니다: {video_path.name}")
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"⏭️  자막있는 영상 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 영상을 삭제하고 다시 생성합니다...")
                try:
                    video_path.unlink()
                    logger.info(f"   삭제 완료: {video_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # WITH_SUB_VIDEO 모듈 경로 추가
            with_sub_video_dir = Path(__file__).parent / 'WITH_SUB_VIDEO'
            if str(with_sub_video_dir) not in sys.path:
                sys.path.insert(0, str(with_sub_video_dir))
            
            from whisper_subtitle import WhisperSubtitleGenerator
            from subtitle_overlay import SubtitleOverlay
            
            logger.info(f"자막있는 영상 생성을 시작합니다...")
            
            # Step 1-1: Whisper 자막 생성
            logger.info("  🎤 Whisper로 자막 생성 중...")
            whisper_gen = WhisperSubtitleGenerator(self.session_path)
            subtitle_data = whisper_gen.generate_subtitles()
            
            if not subtitle_data:
                logger.error("  ❌ Whisper 자막 생성 실패")
                return False
            
            logger.info(f"  ✅ Whisper 자막 생성 완료: {subtitle_data['subtitle_count']}개")
            
            # Step 1-2: 자막 오버레이
            logger.info("  🎬 자막 오버레이 중...")
            overlay = SubtitleOverlay(self.session_path)
            
            # JSON → SRT 변환 확인
            audio_dir = self.session_path / "audio"
            json_file = audio_dir / "merged_audio_subtitles.json"
            srt_file = audio_dir / "merged_audio.srt"
            
            if json_file.exists() and not srt_file.exists():
                overlay.create_srt_from_json()
            
            # 자막 적용
            success = overlay.apply_subtitles()
            
            if success:
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"✅ 자막있는 영상 생성 완료")
                logger.info(f"   크기: {file_size_mb:.1f} MB")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 자막있는 영상 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step2_create_repeat_video(self) -> bool:
        """Step 2: 따라하기 영상 생성 (세그먼트 생성 + 병합)"""
        step_name = "따라하기 영상 생성"
        self._print_step(2, step_name)
        
        # 기존 영상 확인
        video_path = self.session_path / "video" / "repeat_with_subtitle.mp4"
        if video_path.exists():
            if not self.overwrite_repeat:
                logger.info(f"✅ 따라하기 영상이 이미 존재합니다: {video_path.name}")
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"⏭️  따라하기 영상 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 영상을 삭제하고 다시 생성합니다...")
                try:
                    video_path.unlink()
                    logger.info(f"   삭제 완료: {video_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # repeat 폴더에서 segment_video_creator 임포트
            repeat_dir = Path(__file__).parent / 'repeat'
            
            if not repeat_dir.exists():
                logger.error(f"repeat 폴더가 없습니다: {repeat_dir}")
                return False
            
            if str(repeat_dir) not in sys.path:
                sys.path.insert(0, str(repeat_dir))
            
            from segment_video_creator import SegmentVideoCreator
            
            logger.info(f"따라하기 영상 생성을 시작합니다...")
            
            # Step 2-1: 세그먼트 영상 생성
            logger.info("  🎬 세그먼트 영상 생성 중...")
            creator = SegmentVideoCreator(str(self.session_path))
            segment_paths = creator.create_all_segments(force_recreate=self.overwrite_repeat)
            
            if not segment_paths:
                logger.error("  ❌ 세그먼트 생성 실패")
                return False
            
            logger.info(f"  ✅ 세그먼트 생성 완료: {len(segment_paths)}개")
            
            # Step 2-2: 세그먼트 병합 (영상 생성)
            logger.info("  🔗 세그먼트 병합 중...")
            
            # 간단한 방법: FFmpeg concat demuxer 사용
            segments_dir = self.session_path / "video" / "segments"
            concat_file = self.session_path / "video" / "concat_list.txt"
            
            # concat 파일 생성
            with open(concat_file, 'w', encoding='utf-8') as f:
                for segment in sorted(segment_paths):
                    segment_abs = segment.absolute()
                    f.write(f"file '{segment_abs}'\n")
            
            # FFmpeg로 병합
            import subprocess
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                str(video_path)
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                logger.error(f"  ❌ 병합 실패: {result.stderr[:200]}")
                return False
            
            # 정리
            logger.info("  🧹 세그먼트 파일 정리 중...")
            creator.cleanup_segments()
            
            if concat_file.exists():
                concat_file.unlink()
            
            success = video_path.exists()
            
            if success:
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"✅ 따라하기 영상 생성 완료")
                logger.info(f"   크기: {file_size_mb:.1f} MB")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 따라하기 영상 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step3_merge_final_video(self) -> bool:
        """Step 3: 최종 영상 병합 (인트로 + 자막O + 따라하기 + 자막X + 아웃트로 + BGM)"""
        step_name = "최종 영상 병합"
        self._print_step(3, step_name)
        
        # 기존 영상 확인 (video/final.mp4)
        video_path = self.session_path / "video" / "final.mp4"
        if video_path.exists():
            if not self.overwrite_final:
                logger.info(f"✅ 최종 영상이 이미 존재합니다: {video_path.name}")
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"⏭️  최종 영상 병합을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 영상을 삭제하고 다시 생성합니다...")
                try:
                    video_path.unlink()
                    logger.info(f"   삭제 완료: {video_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # Final_video 모듈 경로 추가
            # video_merger.py가 Final_video 폴더 또는 루트에 있다고 가정
            final_video_dir = Path(__file__).parent / 'Final_video'
            root_dir = Path(__file__).parent
            
            if str(final_video_dir) not in sys.path:
                sys.path.insert(0, str(final_video_dir))
            if str(root_dir) not in sys.path:
                sys.path.insert(0, str(root_dir))
            
            from video_merger import VideoMerger
            
            logger.info(f"최종 영상 병합을 시작합니다...")
            
            # 병합 실행 (overwrite 파라미터 없이 호출)
            # 이미 기존 파일을 위에서 삭제했으므로 merge_videos()는 새로 생성함
            merger = VideoMerger(str(self.session_path))
            result = merger.merge_videos()
            
            success = result is not None
            
            if success:
                final_video = Path(result)
                file_size_mb = final_video.stat().st_size / (1024 * 1024)
                logger.info(f"✅ 최종 영상 병합 완료: {file_size_mb:.1f} MB")
                
                # 사용된 BGM 정보 출력
                if hasattr(merger, 'used_bgm_numbers'):
                    logger.info(f"🎵 사용된 BGM: {sorted(merger.used_bgm_numbers)}")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 최종 영상 병합 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step4_extract_thumbnail(self) -> bool:
        """Step 4: 썸네일 추출"""
        step_name = "썸네일 추출"
        self._print_step(4, step_name)
        
        # 기존 썸네일 확인
        thumbnail_path = self.session_path / "thumbnail.jpg"
        if thumbnail_path.exists():
            if not self.overwrite_thumbnail:
                logger.info(f"✅ 썸네일이 이미 존재합니다: {thumbnail_path.name}")
                file_size_kb = thumbnail_path.stat().st_size / 1024
                logger.info(f"   크기: {file_size_kb:.1f} KB")
                logger.info(f"⏭️  썸네일 추출을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 썸네일을 삭제하고 다시 생성합니다...")
                try:
                    thumbnail_path.unlink()
                    logger.info(f"   삭제 완료: {thumbnail_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # powerpoint_to_thumbnail 모듈 임포트 (Final_video 폴더에서)
            final_video_dir = Path(__file__).parent / 'Final_video'
            if str(final_video_dir) not in sys.path:
                sys.path.insert(0, str(final_video_dir))
            
            from powerpoint_to_thumbnail import extract_thumbnail_for_session
            
            # 썸네일 추출 실행
            logger.info(f"썸네일 추출을 시작합니다...")
            success = extract_thumbnail_for_session(
                self.session_path, 
                overwrite=True
            )
            
            if success:
                if thumbnail_path.exists():
                    file_size_kb = thumbnail_path.stat().st_size / 1024
                    logger.info(f"✅ 썸네일 생성 완료: {file_size_kb:.1f} KB")
                else:
                    logger.warning("⚠️ 썸네일 함수는 성공했으나 파일을 찾을 수 없습니다")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 썸네일 추출 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step5_generate_metadata(self) -> bool:
        """Step 5: 메타데이터 생성"""
        step_name = "메타데이터 생성"
        self._print_step(5, step_name)
        
        # 기존 메타데이터 확인
        metadata_path = self.session_path / "youtube_upload.yaml"
        if metadata_path.exists():
            if not self.overwrite_metadata:
                logger.info(f"✅ 메타데이터가 이미 존재합니다: {metadata_path.name}")
                file_size_kb = metadata_path.stat().st_size / 1024
                logger.info(f"   크기: {file_size_kb:.1f} KB")
                logger.info(f"⏭️  메타데이터 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 메타데이터를 삭제하고 다시 생성합니다...")
                try:
                    metadata_path.unlink()
                    logger.info(f"   삭제 완료: {metadata_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # metadata_generator 모듈 임포트 (Final_video 폴더에서)
            final_video_dir = Path(__file__).parent / 'Final_video'
            if str(final_video_dir) not in sys.path:
                sys.path.insert(0, str(final_video_dir))
            
            from metadata_generator import MetadataGenerator
            
            # 메타데이터 생성 실행
            logger.info(f"메타데이터 생성을 시작합니다...")
            generator = MetadataGenerator(str(self.session_path))
            success = generator.create_metadata()
            
            if success:
                logger.info(f"✅ 메타데이터 생성 완료")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 메타데이터 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    def step6_generate_english_subtitle(self) -> bool:
        """Step 6: 영어 자막 생성 (Whisper)"""
        step_name = "영어 자막 생성"
        self._print_step(6, step_name)
        
        # 기존 자막 확인
        subtitle_dir = self.session_path / "subtitles"
        english_srt = subtitle_dir / "final_en.srt"
        
        if english_srt.exists():
            if not self.overwrite_english_subtitle:
                logger.info(f"✅ 영어 자막이 이미 존재합니다: {english_srt.name}")
                file_size_kb = english_srt.stat().st_size / 1024
                logger.info(f"   크기: {file_size_kb:.1f} KB")
                logger.info(f"⏭️  영어 자막 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 기존 영어 자막을 삭제하고 다시 생성합니다...")
        
        step_start = datetime.now()
        
        try:
            # translation 모듈 경로 추가
            translation_dir = Path(__file__).parent / 'translation'
            if str(translation_dir) not in sys.path:
                sys.path.insert(0, str(translation_dir))
            
            from subtitle_generator import SubtitleGenerator
            
            logger.info(f"영어 자막 생성을 시작합니다 (Whisper large-v3)...")
            
            generator = SubtitleGenerator(str(self.session_path), model_size="large-v3")
            success = generator.run()
            
            if success:
                file_size_kb = english_srt.stat().st_size / 1024
                logger.info(f"✅ 영어 자막 생성 완료: {file_size_kb:.1f} KB")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 영어 자막 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False

    def step7_translate_subtitles(self) -> bool:
        """Step 7: 다국어 자막 번역 (GPT-4)"""
        step_name = "다국어 자막 번역"
        self._print_step(7, step_name)
        
        # 영어 자막 확인
        subtitle_dir = self.session_path / "subtitles"
        english_srt = subtitle_dir / "final_en.srt"
        
        if not english_srt.exists():
            logger.error(f"❌ 영어 자막이 없습니다: {english_srt}")
            logger.error("   먼저 Step 6을 실행하세요")
            self.step_times[step_name] = 0
            return False
        
        # 번역 대상 언어
        target_languages = ['ko', 'ja', 'zh', 'es', 'pt', 'hi', 'vi', 'id', 'ar']
        
        # 기존 번역 확인
        if not self.overwrite_translated_subtitles:
            existing_translations = []
            for lang in target_languages:
                lang_srt = subtitle_dir / f"final_{lang}.srt"
                if lang_srt.exists():
                    existing_translations.append(lang)
            
            if len(existing_translations) == len(target_languages):
                logger.info(f"✅ 모든 언어의 번역이 이미 존재합니다")
                logger.info(f"   언어: {', '.join(existing_translations)}")
                logger.info(f"⏭️  자막 번역을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                logger.info(f"🔄 일부 언어만 번역되어 있습니다: {', '.join(existing_translations)}")
        
        step_start = datetime.now()
        
        try:
            # translation 모듈 경로 추가
            translation_dir = Path(__file__).parent / 'translation'
            if str(translation_dir) not in sys.path:
                sys.path.insert(0, str(translation_dir))
            
            from subtitle_translator import SubtitleTranslator
            
            logger.info(f"다국어 자막 번역을 시작합니다 (GPT-4o-mini)...")
            logger.info(f"번역 언어: {', '.join(target_languages)}")
            
            translator = SubtitleTranslator(str(self.session_path))
            results = translator.translate_all(languages=target_languages, force=self.overwrite_translated_subtitles)
            
            success = all(results.values())
            success_count = sum(results.values())
            
            if success:
                logger.info(f"✅ 모든 언어 번역 완료 ({success_count}/{len(results)})")
            else:
                logger.warning(f"⚠️  일부 언어 번역 실패 ({success_count}/{len(results)})")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 자막 번역 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False

    def step8_generate_multilingual_metadata(self) -> bool:
        """Step 8: 다국어 메타데이터 생성"""
        step_name = "다국어 메타데이터 생성"
        self._print_step(8, step_name)
        
        # topic_info.yaml 확인
        topic_file = self.session_path / "topic_info.yaml"
        if not topic_file.exists():
            logger.error(f"❌ topic_info.yaml이 없습니다: {topic_file}")
            logger.error("   다국어 메타데이터 생성을 건너뜁니다")
            self.step_times[step_name] = 0
            return False
        
        # 메타데이터 출력 디렉토리
        metadata_dir = self.session_path / "youtube_metadata"
        
        # 기존 메타데이터 확인
        if not self.overwrite_multilingual_metadata:
            target_languages = ['ko', 'ja', 'zh', 'es', 'pt', 'hi', 'vi', 'id', 'ar']
            existing_metadata = []
            for lang in target_languages:
                metadata_file = metadata_dir / f"youtube_upload_{lang}.yaml"
                if metadata_file.exists():
                    existing_metadata.append(lang)
            
            if len(existing_metadata) == len(target_languages):
                logger.info(f"✅ 모든 언어의 메타데이터가 이미 존재합니다")
                logger.info(f"   언어: {', '.join(existing_metadata)}")
                logger.info(f"⏭️  다국어 메타데이터 생성을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
        
        step_start = datetime.now()
        
        try:
            # translation 모듈 경로 추가
            translation_dir = Path(__file__).parent / 'translation'
            if str(translation_dir) not in sys.path:
                sys.path.insert(0, str(translation_dir))
            
            from multi_metadata import MultilingualMetadataGenerator
            
            logger.info(f"다국어 메타데이터 생성을 시작합니다...")
            
            generator = MultilingualMetadataGenerator(str(self.session_path))
            results = generator.generate_all()
            
            success = all(results.values())
            success_count = sum(results.values())
            
            if success:
                logger.info(f"✅ 모든 언어 메타데이터 생성 완료 ({success_count}/{len(results)})")
            else:
                logger.warning(f"⚠️  일부 언어 메타데이터 생성 실패 ({success_count}/{len(results)})")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 다국어 메타데이터 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False

    
    def run(self, tasks: List[int] = None) -> bool:
        """
        파이프라인 실행
        
        Args:
            tasks: 실행할 작업 번호 리스트 (None이면 전체 실행)
                   [0, 1, 2, 3, 4, 5] = [자막없는, 자막있는, 따라하기, 최종병합, 썸네일, 메타데이터]
        """
        self.start_time = datetime.now()
        
        self._print_header("YouTube 콘텐츠 제작 통합 파이프라인 시작")
        logger.info(f"세션: {self.session_path.name}")
        logger.info(f"시작 시간: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 세션 검증
        if not self.verify_session():
            logger.error("세션 검증 실패")
            return False
        
        # 전체 실행 또는 선택 실행
        if tasks is None:
            tasks = [0, 1, 2, 3, 4, 5, 6, 7, 8]  # 전체
        
        logger.info(f"실행할 작업: {tasks}")
        
        # Step 0: 자막없는 영상 생성
        if 0 in tasks:
            self.results['no_subtitle_video'] = self.step0_create_no_subtitle_video()
            if not self.results['no_subtitle_video']:
                logger.error("Step 0 실패")
                if 1 in tasks or 3 in tasks:  # 자막있는 영상이나 최종 병합이 포함되어 있으면 중단
                    logger.error("후속 작업에 필요하므로 파이프라인 중단")
                    return False
        
        # Step 1: 자막있는 영상 생성
        if 1 in tasks:
            self.results['with_subtitle_video'] = self.step1_create_with_subtitle_video()
            if not self.results['with_subtitle_video']:
                logger.error("Step 1 실패")
                if 3 in tasks:  # 최종 병합이 포함되어 있으면 중단
                    logger.error("최종 병합에 필요하므로 파이프라인 중단")
                    return False
        
        # Step 2: 따라하기 영상 생성
        if 2 in tasks:
            self.results['repeat_video'] = self.step2_create_repeat_video()
            if not self.results['repeat_video']:
                logger.warning("Step 2 실패 - 따라하기 없이 계속 진행")
        
        # Step 3: 최종 영상 병합
        if 3 in tasks:
            self.results['final_video'] = self.step3_merge_final_video()
            if not self.results['final_video']:
                logger.error("Step 3 실패 - 파이프라인 중단")
                return False
        
        # Step 4: 썸네일 추출
        if 4 in tasks:
            self.results['thumbnail'] = self.step4_extract_thumbnail()
            if not self.results['thumbnail']:
                logger.warning("Step 4 실패 - 계속 진행")
        
        # Step 5: 메타데이터 생성
        if 5 in tasks:
            self.results['metadata'] = self.step5_generate_metadata()
            if not self.results['metadata']:
                logger.warning("Step 5 실패 - 계속 진행")
        

        # Step 6: 영어 자막 생성
        if 6 in tasks:
            self.results['english_subtitle'] = self.step6_generate_english_subtitle()
            if not self.results['english_subtitle']:
                logger.warning("Step 6 실패")
                if 7 in tasks:  # 번역이 포함되어 있으면 중단
                    logger.error("번역에 필요하므로 파이프라인 중단")
                    return False
        
        # Step 7: 다국어 자막 번역
        if 7 in tasks:
            self.results['translated_subtitles'] = self.step7_translate_subtitles()
            if not self.results['translated_subtitles']:
                logger.warning("Step 7 실패 - 계속 진행")
        
        # Step 8: 다국어 메타데이터 생성
        if 8 in tasks:
            self.results['multilingual_metadata'] = self.step8_generate_multilingual_metadata()
            if not self.results['multilingual_metadata']:
                logger.warning("Step 8 실패 - 계속 진행")
        # 최종 결과 출력
        self._print_final_summary()
        
        return True
    
    def _print_final_summary(self):
        """최종 요약 출력"""
        end_time = datetime.now()
        total_elapsed = (end_time - self.start_time).total_seconds()
        
        self._print_header("파이프라인 완료")
        
        print(f"{Fore.CYAN}📊 실행 결과:")
        print(f"{Fore.CYAN}{'─'*70}\n")
        
        steps = [
            ("Step 0: 자막없는 영상 생성", self.results['no_subtitle_video']),
            ("Step 1: 자막있는 영상 생성", self.results['with_subtitle_video']),
            ("Step 2: 따라하기 영상 생성", self.results['repeat_video']),
            ("Step 3: 최종 영상 병합", self.results['final_video']),
            ("Step 4: 썸네일 추출", self.results['thumbnail']),
            ("Step 5: 메타데이터 생성", self.results['metadata']),
            ("Step 6: 영어 자막 생성", self.results['english_subtitle']),
            ("Step 7: 다국어 자막 번역", self.results['translated_subtitles']),
            ("Step 8: 다국어 메타데이터 생성", self.results['multilingual_metadata'])
        ]
        
        for step_name, result in steps:
            status = f"{Fore.GREEN}✅" if result else f"{Fore.RED}❌"
            elapsed = self.step_times.get(step_name.split(': ')[1], 0)
            print(f"  {status} {step_name} ({elapsed:.1f}s)")
        
        print(f"\n{Fore.CYAN}{'─'*70}")
        print(f"{Fore.CYAN}⏱️  총 소요 시간: {total_elapsed:.1f}초 ({total_elapsed/60:.1f}분)")
        print(f"{Fore.CYAN}📁 세션 경로: {self.session_path}")
        print(f"{Fore.CYAN}{'─'*70}\n")
        
        # 생성된 파일 목록
        print(f"{Fore.GREEN}📦 생성된 파일:")
        output_files = [
            ("자막없는 영상", "video/no_subtitle_video.mp4"),
            ("자막있는 영상", "video/with_subtitle_video.mp4"),
            ("따라하기 영상", "video/repeat_with_subtitle.mp4"),
            ("최종 영상", "video/final.mp4"),
            ("썸네일", "thumbnail.jpg"),
            ("메타데이터", "youtube_upload.yaml"),
            ("영어 자막", "subtitles/final_en.srt"),
            ("한국어 자막", "subtitles/final_ko.srt"),
            ("다국어 메타데이터", "youtube_metadata/youtube_upload_ko.yaml")
        ]
        
        for file_desc, file_path in output_files:
            full_path = self.session_path / file_path
            if full_path.exists():
                size = full_path.stat().st_size
                if size > 1024 * 1024:  # MB
                    size_str = f"{size / (1024 * 1024):.1f} MB"
                else:  # KB
                    size_str = f"{size / 1024:.1f} KB"
                print(f"  {Fore.GREEN}✅ {file_desc}: {file_path} ({size_str})")
            else:
                print(f"  {Fore.YELLOW}⊘ {file_desc}: {file_path} (생성 안됨)")
        
        logger.info(f"파이프라인 완료 - 총 {total_elapsed:.1f}초 소요")


def select_project_interactive():
    """대화형 프로젝트 선택"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        logger.error("data 디렉토리가 존재하지 않습니다")
        return None
    
    # script.json이 있는 프로젝트만 선택
    projects = []
    for item in sorted(data_dir.iterdir()):
        if item.is_dir() and (item / "script.json").exists():
            projects.append(item)
    
    if not projects:
        logger.error("사용 가능한 프로젝트가 없습니다")
        return None
    
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}프로젝트 선택")
    print(f"{Fore.CYAN}{'='*70}\n")
    
    for i, project in enumerate(projects, 1):
        # 프로젝트 정보 확인
        video_dir = project / "video"
        has_no_sub = (video_dir / "no_subtitle_video.mp4").exists()
        has_with_sub = (video_dir / "with_subtitle_video.mp4").exists()
        has_repeat = (video_dir / "repeat_with_subtitle.mp4").exists()
        has_final = (video_dir / "final.mp4").exists()
        has_thumbnail = (project / "thumbnail.jpg").exists()
        has_metadata = (project / "youtube_upload.yaml").exists()
        
        status_icons = []
        if has_no_sub:
            status_icons.append(f"{Fore.GREEN}📹")
        if has_with_sub:
            status_icons.append(f"{Fore.GREEN}📝")
        if has_repeat:
            status_icons.append(f"{Fore.GREEN}🔁")
        if has_final:
            status_icons.append(f"{Fore.GREEN}🎬")
        if has_thumbnail:
            status_icons.append(f"{Fore.GREEN}🖼️")
        if has_metadata:
            status_icons.append(f"{Fore.GREEN}📄")
        
        status_str = " ".join(status_icons) if status_icons else f"{Fore.YELLOW}⚠️ 미완성"
        
        print(f"  {Fore.WHITE}[{i}] {Fore.CYAN}{project.name}")
        print(f"      {status_str}")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    print(f"{Fore.YELLOW}범례: 📹=자막없는 📝=자막있는 🔁=따라하기 🎬=최종 🖼️=썸네일 📄=메타")
    print(f"{Fore.CYAN}{'─'*70}\n")
    
    while True:
        try:
            choice = input(f"{Fore.YELLOW}프로젝트 번호를 입력하세요 (1-{len(projects)}, q=취소): {Fore.WHITE}").strip()
            
            if choice.lower() == 'q':
                print(f"{Fore.YELLOW}사용자가 취소했습니다")
                return None
            
            choice_num = int(choice)
            if 1 <= choice_num <= len(projects):
                selected_project = projects[choice_num - 1]
                print(f"\n{Fore.GREEN}✅ 선택됨: {selected_project.name}")
                return selected_project
            else:
                print(f"{Fore.RED}잘못된 번호입니다. 1-{len(projects)} 사이의 숫자를 입력하세요")
        except ValueError:
            print(f"{Fore.RED}잘못된 입력입니다. 숫자 또는 'q'를 입력하세요")
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}사용자가 취소했습니다")
            return None


def select_tasks_interactive(session_path: Path) -> List[int]:
    """대화형 작업 선택"""
    
    # 기존 파일 확인
    existing_files = {
        0: (session_path / "video/no_subtitle_video.mp4").exists(),
        1: (session_path / "video/with_subtitle_video.mp4").exists(),
        2: (session_path / "video/repeat_with_subtitle.mp4").exists(),
        3: (session_path / "video" / "final.mp4").exists(),
        4: (session_path / "thumbnail.jpg").exists(),
        5: (session_path / "youtube_upload.yaml").exists(),
        6: (session_path / "subtitles/final_en.srt").exists(),
        7: (session_path / "subtitles/final_ko.srt").exists(),  # 대표로 한국어 체크
        8: (session_path / "youtube_metadata/youtube_upload_ko.yaml").exists()  # 대표로 한국어 체크
    }
    
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}작업 선택")
    print(f"{Fore.CYAN}{'='*70}\n")
    
    tasks = [
        (0, "자막없는 영상 생성", "no_subtitle_video.mp4"),
        (1, "자막있는 영상 생성", "with_subtitle_video.mp4"),
        (2, "따라하기 영상 생성", "repeat_with_subtitle.mp4"),
        (3, "최종 영상 병합", "final.mp4"),
        (4, "썸네일 추출", "thumbnail.jpg"),
        (5, "메타데이터 생성", "youtube_upload.yaml"),
        (6, "영어 자막 생성", "subtitles/final_en.srt"),
        (7, "다국어 자막 번역", "subtitles/final_ko.srt"),
        (8, "다국어 메타데이터 생성", "youtube_metadata/")
    ]
    
    for task_id, task_name, file_name in tasks:
        status = f"{Fore.GREEN}✅ 완료" if existing_files[task_id] else f"{Fore.YELLOW}⚠️ 미완성"
        print(f"  [{task_id}] {Fore.CYAN}{task_name}")
        print(f"      {status} {Fore.WHITE}({file_name})")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    print(f"{Fore.CYAN}선택 옵션:")
    print(f"  [A] 전체 실행 (0+1+2+3+4+5+6+7+8)")
    print(f"  [0-8] 개별 작업 번호 (콤마로 구분, 예: 0,1,3 또는 6,7,8)")
    print(f"  [Q] 취소")
    print(f"{Fore.CYAN}{'─'*70}")
    
    while True:
        try:
            choice = input(f"\n{Fore.YELLOW}실행할 작업을 선택하세요: {Fore.WHITE}").strip().upper()
            
            if choice == 'Q':
                print(f"{Fore.YELLOW}사용자가 취소했습니다")
                return None
            
            if choice == 'A' or choice == '':
                print(f"{Fore.GREEN}✅ 전체 작업 실행")
                return [0, 1, 2, 3, 4, 5, 6, 7, 8]
            
            # 개별 번호 파싱
            selected = []
            for num in choice.replace(' ', '').split(','):
                if num.isdigit() and 0 <= int(num) <= 8:
                    selected.append(int(num))
                else:
                    print(f"{Fore.RED}잘못된 번호입니다: {num}")
                    break
            else:
                if selected:
                    selected = sorted(list(set(selected)))  # 중복 제거 및 정렬
                    task_names = [tasks[i][1] for i in selected]
                    print(f"{Fore.GREEN}✅ 선택된 작업: {', '.join(task_names)}")
                    return selected
            
            print(f"{Fore.RED}올바른 형식으로 입력하세요 (예: 0,1,3 또는 A)")
            
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}사용자가 취소했습니다")
            return None


def ask_overwrite_options(session_path: Path, selected_tasks: List[int]) -> Dict[str, bool]:
    """기존 파일이 있을 때 덮어쓰기 옵션 물어보기 (선택된 작업만)"""
    options = {
        'no_subtitle': False,
        'with_subtitle': False,
        'repeat': False,
        'final': False,
        'thumbnail': False,
        'metadata': False,
        'english_subtitle': False,
        'translated_subtitles': False,
        'multilingual_metadata': False
    }
    
    task_to_option = {
        0: ('no_subtitle', 'video/no_subtitle_video.mp4', '자막없는 영상'),
        1: ('with_subtitle', 'video/with_subtitle_video.mp4', '자막있는 영상'),
        2: ('repeat', 'video/repeat_with_subtitle.mp4', '따라하기 영상'),
        3: ('final', 'video/final.mp4', '최종 영상'),
        4: ('thumbnail', 'thumbnail.jpg', '썸네일'),
        5: ('metadata', 'youtube_upload.yaml', '메타데이터'),
        6: ('english_subtitle', 'subtitles/final_en.srt', '영어 자막'),
        7: ('translated_subtitles', 'subtitles/final_ko.srt', '다국어 자막'),
        8: ('multilingual_metadata', 'youtube_metadata/youtube_upload_ko.yaml', '다국어 메타데이터')
    }
    
    # 선택된 작업 중 기존 파일이 있는지 확인
    existing_in_selected = {}
    for task_id in selected_tasks:
        option_name, file_path, task_name = task_to_option[task_id]
        full_path = session_path / file_path
        if full_path.exists():
            existing_in_selected[task_id] = (option_name, file_path, task_name, full_path)
    
    if not existing_in_selected:
        print(f"\n{Fore.CYAN}ℹ️  선택한 작업에 기존 파일이 없습니다. 모든 파일을 생성합니다.")
        return options
    
    print(f"\n{Fore.YELLOW}{'='*70}")
    print(f"{Fore.YELLOW}기존 파일 발견 (선택된 작업)")
    print(f"{Fore.YELLOW}{'='*70}\n")
    
    for task_id, (option_name, file_path, task_name, full_path) in existing_in_selected.items():
        size = full_path.stat().st_size
        if size > 1024 * 1024:  # MB
            size_str = f"{size / (1024 * 1024):.1f} MB"
        else:  # KB
            size_str = f"{size / 1024:.1f} KB"
        print(f"  {Fore.GREEN}✅ [{task_id}] {task_name}: {file_path} {Fore.WHITE}({size_str})")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    print(f"{Fore.CYAN}덮어쓰기 옵션:")
    print(f"  [1] 기존 파일 유지 (있으면 건너뛰기) - 빠름")
    print(f"  [2] 모든 파일 재생성 (전부 덮어쓰기) - 느림")
    print(f"  [3] 개별 선택 (파일별로 선택)")
    print(f"{Fore.CYAN}{'─'*70}")
    
    while True:
        try:
            choice = input(f"\n{Fore.YELLOW}옵션을 선택하세요 (1-3, Enter=1): {Fore.WHITE}").strip() or "1"
            
            if choice == '1':
                print(f"{Fore.GREEN}✅ 기존 파일을 유지하고 있으면 건너뜁니다")
                return options
            
            elif choice == '2':
                print(f"{Fore.GREEN}✅ 선택한 작업의 모든 파일을 재생성합니다")
                # 선택된 작업 중 기존 파일이 있는 것만 True로 설정
                for task_id in selected_tasks:
                    option_name, _, _ = task_to_option.get(task_id, (None, None, None))
                    if option_name and task_id in existing_in_selected:
                        options[option_name] = True
                return options
            
            elif choice == '3':
                print(f"\n{Fore.CYAN}개별 선택:")
                
                for task_id in sorted(existing_in_selected.keys()):
                    option_name, file_path, task_name, _ = existing_in_selected[task_id]
                    response = input(f"  {Fore.YELLOW}[{task_id}] {file_path}를 덮어쓰시겠습니까? (y/N): {Fore.WHITE}").strip().lower()
                    options[option_name] = response == 'y'
                
                print(f"\n{Fore.GREEN}✅ 개별 옵션이 설정되었습니다")
                return options
            
            else:
                print(f"{Fore.RED}잘못된 옵션입니다. 1, 2, 또는 3을 입력하세요")
                
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}기본값 사용 (기존 파일 유지)")
            return options


def main():
    """메인 실행 함수"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='YouTube 콘텐츠 제작 통합 파이프라인',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예제:
  # 대화형 모드 (프로젝트 선택 + 작업 선택 + 덮어쓰기 옵션)
  python integrated_pipeline.py
  
  # 특정 프로젝트 지정
  python integrated_pipeline.py --project test
  
  # 특정 작업만 실행
  python integrated_pipeline.py --project test --tasks 0,1,2
  
  # 모든 파일 덮어쓰기
  python integrated_pipeline.py --project test --overwrite-all
  
  # 특정 파일만 덮어쓰기
  python integrated_pipeline.py --project test --overwrite-no-subtitle --overwrite-final
        """
    )
    
    parser.add_argument(
        '--project',
        type=str,
        help='프로젝트 이름 (지정하지 않으면 대화형 선택)'
    )
    
    parser.add_argument(
        '--tasks',
        type=str,
        help='실행할 작업 번호 (콤마로 구분, 예: 0,1,3 또는 all)'
    )
    
    parser.add_argument(
        '--overwrite-all',
        action='store_true',
        help='모든 기존 파일 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-no-subtitle',
        action='store_true',
        help='자막없는 영상 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-with-subtitle',
        action='store_true',
        help='자막있는 영상 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-repeat',
        action='store_true',
        help='따라하기 영상 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-final',
        action='store_true',
        help='최종 영상 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-thumbnail',
        action='store_true',
        help='썸네일 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-metadata',
        action='store_true',
        help='메타데이터 덮어쓰기'
    )
    

    parser.add_argument(
        '--overwrite-english-subtitle',
        action='store_true',
        help='영어 자막 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-translated-subtitles',
        action='store_true',
        help='번역된 자막 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-multilingual-metadata',
        action='store_true',
        help='다국어 메타데이터 덮어쓰기'
    )
    parser.add_argument(
        '--non-interactive',
        action='store_true',
        help='비대화형 모드 (프롬프트 없이 실행)'
    )
    
    args = parser.parse_args()
    
    # Step 1: 프로젝트 선택
    if args.project:
        session_path = Path("data") / args.project
        if not session_path.exists():
            logger.error(f"프로젝트를 찾을 수 없습니다: {session_path}")
            sys.exit(1)
        
        # script.json 확인
        script_file = session_path / "script.json"
        if not script_file.exists():
            logger.error(f"유효한 프로젝트가 아닙니다 (script.json 없음): {session_path}")
            sys.exit(1)
        
        logger.info(f"프로젝트 사용: {session_path.name}")
    else:
        # 대화형 선택
        session_path = select_project_interactive()
        if not session_path:
            logger.info("프로젝트가 선택되지 않았습니다")
            sys.exit(0)
    
    # Step 2: 작업 선택
    if args.tasks:
        if args.tasks.lower() == 'all':
            selected_tasks = [0, 1, 2, 3, 4, 5]
        else:
            try:
                selected_tasks = [int(x.strip()) for x in args.tasks.split(',')]
                selected_tasks = [t for t in selected_tasks if 0 <= t <= 8]
            except:
                logger.error(f"잘못된 작업 번호 형식: {args.tasks}")
                sys.exit(1)
        
        print(f"\n{Fore.CYAN}ℹ️  선택된 작업: {selected_tasks}")
    else:
        # 대화형 선택
        selected_tasks = select_tasks_interactive(session_path)
        if selected_tasks is None:
            logger.info("작업이 선택되지 않았습니다")
            sys.exit(0)
    
    # Step 3: 덮어쓰기 옵션 결정
    if args.non_interactive:
        # 비대화형 모드: 커맨드라인 인자 사용
        overwrite_options = {
            'no_subtitle': args.overwrite_all or args.overwrite_no_subtitle,
            'with_subtitle': args.overwrite_all or args.overwrite_with_subtitle,
            'repeat': args.overwrite_all or args.overwrite_repeat,
            'final': args.overwrite_all or args.overwrite_final,
            'thumbnail': args.overwrite_all or args.overwrite_thumbnail,
            'metadata': args.overwrite_all or args.overwrite_metadata,
            'english_subtitle': args.overwrite_all or args.overwrite_english_subtitle,
            'translated_subtitles': args.overwrite_all or args.overwrite_translated_subtitles,
            'multilingual_metadata': args.overwrite_all or args.overwrite_multilingual_metadata
        }
    else:
        # 대화형 모드: 사용자에게 물어보기
        if args.overwrite_all:
            overwrite_options = {
                'no_subtitle': True,
                'with_subtitle': True,
                'repeat': True,
                'final': True,
                'thumbnail': True,
                'metadata': True,
                'english_subtitle': True,
                'translated_subtitles': True,
                'multilingual_metadata': True
            }
            print(f"\n{Fore.CYAN}ℹ️  덮어쓰기 모드: 모든 파일을 재생성합니다")
        elif any([args.overwrite_no_subtitle, args.overwrite_with_subtitle, args.overwrite_repeat, 
                  args.overwrite_final, args.overwrite_thumbnail, args.overwrite_metadata]):
            overwrite_options = {
                'no_subtitle': args.overwrite_no_subtitle,
                'with_subtitle': args.overwrite_with_subtitle,
                'repeat': args.overwrite_repeat,
                'final': args.overwrite_final,
                'thumbnail': args.overwrite_thumbnail,
                'metadata': args.overwrite_metadata,
                'english_subtitle': args.overwrite_english_subtitle,
                'translated_subtitles': args.overwrite_translated_subtitles,
                'multilingual_metadata': args.overwrite_multilingual_metadata
            }
            print(f"\n{Fore.CYAN}ℹ️  덮어쓰기 모드: 커맨드라인 옵션 사용")
        else:
            overwrite_options = ask_overwrite_options(session_path, selected_tasks)
    
    # 실행 요약 출력
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}실행 요약")
    print(f"{Fore.CYAN}{'='*70}")
    
    task_names = {
        0: "자막없는 영상 생성",
        1: "자막있는 영상 생성",
        2: "따라하기 영상 생성",
        3: "최종 영상 병합",
        4: "썸네일 추출",
        5: "메타데이터 생성",
        6: "영어 자막 생성",
        7: "다국어 자막 번역",
        8: "다국어 메타데이터 생성"
    }
    
    print(f"  {Fore.WHITE}프로젝트: {Fore.CYAN}{session_path.name}")
    print(f"  {Fore.WHITE}실행 작업: {Fore.CYAN}{', '.join([task_names[t] for t in selected_tasks])}")
    
    overwrite_list = [k for k, v in overwrite_options.items() if v]
    if overwrite_list:
        print(f"  {Fore.WHITE}덮어쓰기: {Fore.YELLOW}{', '.join(overwrite_list)}")
    else:
        print(f"  {Fore.WHITE}덮어쓰기: {Fore.GREEN}기존 파일 유지")
    
    print(f"{Fore.CYAN}{'='*70}\n")
    
    # 파이프라인 실행
    pipeline = IntegratedContentPipeline(
        session_path=session_path,
        overwrite_no_subtitle=overwrite_options['no_subtitle'],
        overwrite_with_subtitle=overwrite_options['with_subtitle'],
        overwrite_repeat=overwrite_options['repeat'],
        overwrite_final=overwrite_options['final'],
        overwrite_thumbnail=overwrite_options['thumbnail'],
        overwrite_metadata=overwrite_options['metadata'],
        overwrite_english_subtitle=overwrite_options['english_subtitle'],
        overwrite_translated_subtitles=overwrite_options['translated_subtitles'],
        overwrite_multilingual_metadata=overwrite_options['multilingual_metadata']
    )
    
    success = pipeline.run(tasks=selected_tasks)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
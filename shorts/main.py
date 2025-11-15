"""
YouTube Shorts 비디오 생성 메인 파이프라인
Scene별 쇼츠 비디오 자동 생성
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from colorama import Fore, Style, init

# 로컬 모듈 import
from image_extractor import ShortsImageExtractor
from segment_creator import SegmentVideoCreator
from video_merger import VideoMerger

# 컬러 출력 초기화
init(autoreset=True)

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ShortsVideoMain:
    """Shorts 비디오 생성 메인 클래스"""
    
    def __init__(self, session_path: Path):
        """
        초기화
        
        Args:
            session_path: 세션 경로 (예: data/251115 japanfood)
        """
        self.session_path = Path(session_path)
        
        # 경로 설정
        self.script_file = self.session_path / "script.json"
        self.images_shorts_dir = self.session_path / "images_shorts"
        self.audio_dir = self.session_path / "audio"
        self.output_dir = self.session_path / "video_shorts"
        self.output_dir.mkdir(exist_ok=True)
        
        # Assets 경로
        self.assets_dir = self.session_path.parent.parent / "assets"
        
        # 스크립트 로드
        if not self.script_file.exists():
            raise FileNotFoundError(f"script.json 없음: {self.script_file}")
        
        with open(self.script_file, 'r', encoding='utf-8') as f:
            self.script_data = json.load(f)
        
        self.scene_count = len(self.script_data.get('scenes', []))
        
        # 모듈 초기화
        self.image_extractor = ShortsImageExtractor(self.session_path)
        self.segment_creator = SegmentVideoCreator(self.assets_dir)
        self.video_merger = VideoMerger(self.assets_dir)
        
        logger.info(f"{Fore.CYAN}{'='*70}")
        logger.info(f"{Fore.CYAN}🎬 YouTube Shorts 비디오 생성 파이프라인")
        logger.info(f"{Fore.CYAN}{'='*70}")
        logger.info(f"   세션: {self.session_path.name}")
        logger.info(f"   Scene 개수: {self.scene_count}개")
        logger.info(f"   스크립트: {self.script_file.name}")
        logger.info(f"   출력: {self.output_dir}")
        logger.info(f"{Fore.CYAN}{'='*70}\n")
    
    def run_full_pipeline(
        self,
        extract_images: bool = True,
        overwrite: bool = False,
        scenes: Optional[List[int]] = None
    ) -> Dict[int, Optional[Path]]:
        """
        전체 파이프라인 실행
        
        Args:
            extract_images: 이미지 추출 여부
            overwrite: 기존 파일 덮어쓰기 여부
            scenes: 처리할 Scene 번호 리스트 (None이면 전체)
            
        Returns:
            Scene별 생성된 비디오 경로 딕셔너리
        """
        results = {}
        
        # 1. 이미지 추출 (옵션)
        if extract_images:
            logger.info(f"{Fore.YELLOW}{'='*70}")
            logger.info(f"{Fore.YELLOW}Step 1: 이미지 추출 (shorts.pptx → PNG)")
            if overwrite:
                logger.info(f"{Fore.YELLOW}   모드: 덮어쓰기")
            logger.info(f"{Fore.YELLOW}{'='*70}\n")
            
            success = self.image_extractor.extract_all(
                scene_count=self.scene_count,
                overwrite=overwrite
            )
            
            if not success:
                logger.error(f"{Fore.RED}❌ 이미지 추출 실패")
                return results
        else:
            # 기존 이미지 확인
            existing = self.image_extractor.check_existing_images(self.scene_count)
            if not all(existing.values()):
                logger.warning(f"{Fore.YELLOW}⚠️ 일부 이미지 없음, 추출 필요")
        
        # 2. Scene별 비디오 생성
        if scenes is None:
            scenes = list(range(1, self.scene_count + 1))
        
        logger.info(f"\n{Fore.YELLOW}{'='*70}")
        logger.info(f"{Fore.YELLOW}Step 2: Scene별 쇼츠 비디오 생성")
        logger.info(f"{Fore.YELLOW}   처리할 Scene: {scenes}")
        logger.info(f"{Fore.YELLOW}{'='*70}\n")
        
        for scene_num in scenes:
            if scene_num < 1 or scene_num > self.scene_count:
                logger.warning(f"⚠️ Scene {scene_num}: 범위 벗어남 (1~{self.scene_count})")
                continue
            
            video_path = self.create_shorts_for_scene(scene_num, overwrite)
            results[scene_num] = video_path
        
        # 3. 결과 요약
        self._print_summary(results)
        
        return results
    
    def create_shorts_for_scene(self, scene_num: int, overwrite: bool = False) -> Optional[Path]:
        """
        특정 Scene의 쇼츠 비디오 생성
        
        Args:
            scene_num: Scene 번호 (1부터 시작)
            overwrite: 기존 비디오 덮어쓰기 여부
            
        Returns:
            생성된 비디오 경로 (실패시 None)
        """
        logger.info(f"{Fore.CYAN}{'─'*70}")
        logger.info(f"{Fore.CYAN}🎬 Scene {scene_num} 처리 시작")
        logger.info(f"{Fore.CYAN}{'─'*70}")
        
        # 기존 파일 확인
        final_output = self.output_dir / f"shorts_scene_{scene_num:02d}.mp4"
        
        if final_output.exists() and not overwrite:
            file_size_mb = final_output.stat().st_size / (1024 * 1024)
            duration = self._get_video_duration(final_output)
            logger.info(f"{Fore.YELLOW}   ⏭️ 이미 존재: {final_output.name}")
            logger.info(f"{Fore.YELLOW}      크기: {file_size_mb:.1f} MB")
            logger.info(f"{Fore.YELLOW}      길이: {duration:.1f}초")
            logger.info(f"{Fore.YELLOW}   💡 덮어쓰려면 --overwrite 옵션 사용\n")
            return final_output
        
        try:
            # 1. 리소스 수집
            image = self._get_scene_image(scene_num)
            tts_files = self._get_scene_tts_files(scene_num)
            narrations = self._get_scene_narrations(scene_num)
            
            # 검증
            if not image or not image.exists():
                logger.error(f"   ❌ 이미지 없음: scene_{scene_num:02d}.png")
                return None
            
            if not tts_files:
                logger.error(f"   ❌ TTS 파일 없음")
                return None
            
            if len(tts_files) != len(narrations):
                logger.warning(
                    f"   ⚠️ TTS({len(tts_files)})와 나레이션({len(narrations)}) 개수 불일치"
                )
                min_count = min(len(tts_files), len(narrations))
                tts_files = tts_files[:min_count]
                narrations = narrations[:min_count]
            
            logger.info(f"   이미지: {image.name}")
            logger.info(f"   TTS 파일: {len(tts_files)}개")
            logger.info(f"   나레이션: {len(narrations)}개")
            
            # 2. 세그먼트 비디오 생성
            logger.info(f"\n   🎨 세그먼트 비디오 생성:")
            
            segments = []
            temp_dir = self.output_dir / f"temp_scene_{scene_num:02d}"
            temp_dir.mkdir(exist_ok=True)
            
            for idx, (tts_file, text) in enumerate(zip(tts_files, narrations), 1):
                logger.info(f"   [{idx}/{len(tts_files)}] {text[:50]}...")
                
                segment_output = temp_dir / f"segment_{idx:02d}.mp4"
                
                segment_video = self.segment_creator.create_segment(
                    image=image,
                    audio=tts_file,
                    text=text,
                    output=segment_output
                )
                
                if segment_video:
                    segments.append(segment_video)
                    logger.info(f"        ✅ 완료")
                else:
                    logger.warning(f"        ⚠️ 실패")
            
            if not segments:
                logger.error(f"   ❌ 생성된 세그먼트 없음")
                return None
            
            logger.info(f"\n   ✅ 세그먼트 생성 완료: {len(segments)}개")
            
            # 3. Intro + 세그먼트 + Outro 병합
            logger.info(f"\n   🔗 비디오 병합:")
            
            merged_output = temp_dir / "merged.mp4"
            merged_video = self.video_merger.merge_with_intro_outro(
                segments=segments,
                output=merged_output,
                temp_dir=temp_dir
            )
            
            if not merged_video:
                logger.error(f"   ❌ 병합 실패")
                return None
            
            # 4. BGM 추가
            logger.info(f"\n   🎵 BGM 추가:")
            
            final_output = self.output_dir / f"shorts_scene_{scene_num:02d}.mp4"
            final_video = self.video_merger.add_bgm(
                video=merged_video,
                output=final_output
            )
            
            # 5. 임시 파일 정리
            logger.info(f"\n   🗑️ 임시 파일 정리:")
            
            deleted_count = 0
            for segment in segments:
                if segment.exists():
                    segment.unlink()
                    deleted_count += 1
            
            if merged_video.exists():
                merged_video.unlink()
                deleted_count += 1
            
            try:
                temp_dir.rmdir()
            except:
                pass
            
            logger.info(f"      ✅ {deleted_count}개 파일 삭제")
            
            # 6. 결과
            if final_video and final_video.exists():
                file_size_mb = final_video.stat().st_size / (1024 * 1024)
                duration = self._get_video_duration(final_video)
                
                logger.info(f"\n{Fore.GREEN}{'─'*70}")
                logger.info(f"{Fore.GREEN}✅ Scene {scene_num} 완료!")
                logger.info(f"{Fore.GREEN}{'─'*70}")
                logger.info(f"{Fore.GREEN}   파일: {final_video.name}")
                logger.info(f"{Fore.GREEN}   크기: {file_size_mb:.1f} MB")
                logger.info(f"{Fore.GREEN}   길이: {duration:.1f}초")
                logger.info(f"{Fore.GREEN}{'─'*70}\n")
                
                return final_video
            else:
                logger.error(f"\n{Fore.RED}❌ Scene {scene_num} 최종 비디오 생성 실패\n")
                return None
            
        except Exception as e:
            logger.error(f"{Fore.RED}❌ Scene {scene_num} 오류: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _get_scene_image(self, scene_num: int) -> Optional[Path]:
        """Scene 이미지 가져오기"""
        return self.images_shorts_dir / f"scene_{scene_num:02d}.png"
    
    def _get_scene_tts_files(self, scene_num: int) -> List[Path]:
        """Scene의 TTS 파일들 가져오기 (순서대로)"""
        pattern = f"scene_{scene_num:02d}_dialogue_01_s*.mp3"
        files = sorted(self.audio_dir.glob(pattern))
        return files
    
    def _get_scene_narrations(self, scene_num: int) -> List[str]:
        """Scene의 narration 텍스트들 가져오기"""
        scenes = self.script_data.get('scenes', [])
        
        if scene_num > len(scenes):
            return []
        
        scene = scenes[scene_num - 1]
        narrations = scene.get('narration', [])
        
        return narrations
    
    def _get_video_duration(self, video_path: Path) -> float:
        """비디오 길이 확인"""
        try:
            import subprocess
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
    
    def _print_summary(self, results: Dict[int, Optional[Path]]):
        """결과 요약 출력"""
        logger.info(f"\n{Fore.CYAN}{'='*70}")
        logger.info(f"{Fore.CYAN}📊 전체 결과 요약")
        logger.info(f"{Fore.CYAN}{'='*70}")
        
        success_count = sum(1 for v in results.values() if v is not None)
        total_count = len(results)
        
        logger.info(f"   전체: {total_count}개")
        logger.info(f"   성공: {success_count}개")
        logger.info(f"   실패: {total_count - success_count}개")
        
        logger.info(f"\n{Fore.CYAN}{'─'*70}")
        
        for scene_num, video_path in sorted(results.items()):
            if video_path:
                file_size_mb = video_path.stat().st_size / (1024 * 1024)
                duration = self._get_video_duration(video_path)
                logger.info(
                    f"   {Fore.GREEN}✅ Scene {scene_num}: {video_path.name} "
                    f"({duration:.1f}초, {file_size_mb:.1f}MB)"
                )
            else:
                logger.info(f"   {Fore.RED}❌ Scene {scene_num}: 생성 실패")
        
        logger.info(f"{Fore.CYAN}{'='*70}\n")


def select_project() -> Optional[tuple]:
    """
    프로젝트 선택 인터랙티브 메뉴
    
    Returns:
        (session_path, overwrite) 튜플 또는 None
    """
    data_dir = Path("data")
    
    if not data_dir.exists():
        logger.error(f"{Fore.RED}❌ data 폴더 없음: {data_dir}")
        return None
    
    # script.json이 있는 폴더만 세션으로 간주
    sessions = sorted(
        [d for d in data_dir.iterdir() 
         if d.is_dir() and (d / "script.json").exists()],
        reverse=True  # 최신순
    )
    
    if not sessions:
        logger.error(f"{Fore.RED}❌ data 폴더에 세션이 없습니다")
        logger.info(f"{Fore.YELLOW}💡 세션 폴더에 script.json 파일이 필요합니다")
        return None
    
    # 프로젝트 선택 메뉴 출력
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}📁 프로젝트 선택")
    print(f"{Fore.CYAN}{'='*70}\n")
    
    for idx, session in enumerate(sessions, 1):
        # 추가 정보 수집
        has_shorts_pptx = (session / "shorts.pptx").exists()
        has_audio = (session / "audio").exists()
        has_images_shorts = (session / "images_shorts").exists()
        
        # 상태 표시
        status_icons = []
        if has_shorts_pptx:
            status_icons.append("📄")
        if has_audio:
            status_icons.append("🎵")
        if has_images_shorts:
            status_icons.append("🖼️")
        
        status = " ".join(status_icons) if status_icons else "📋"
        
        print(f"{Fore.YELLOW}  [{idx}] {Fore.WHITE}{session.name:<30} {status}")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    print(f"{Fore.YELLOW}  [0] {Fore.WHITE}종료")
    print(f"{Fore.CYAN}{'='*70}\n")
    
    # 프로젝트 선택
    try:
        choice = input(f"{Fore.GREEN}프로젝트 번호를 선택하세요: {Style.RESET_ALL}")
        choice_num = int(choice)
        
        if choice_num == 0:
            logger.info(f"{Fore.YELLOW}👋 종료합니다.")
            return None
        
        if 1 <= choice_num <= len(sessions):
            selected = sessions[choice_num - 1]
            logger.info(f"\n{Fore.GREEN}✅ 선택: {selected.name}")
            
            # 덮어쓰기 옵션 선택
            print(f"\n{Fore.CYAN}{'─'*70}")
            print(f"{Fore.CYAN}⚙️  실행 옵션")
            print(f"{Fore.CYAN}{'─'*70}\n")
            print(f"{Fore.YELLOW}  [1] {Fore.WHITE}새로운 파일만 생성 (기존 파일 건너뜀)")
            print(f"{Fore.YELLOW}  [2] {Fore.WHITE}모든 파일 덮어쓰기 (재생성)")
            print(f"\n{Fore.CYAN}{'─'*70}\n")
            
            overwrite_choice = input(f"{Fore.GREEN}옵션을 선택하세요 [1/2] (기본값: 1): {Style.RESET_ALL}").strip()
            
            if overwrite_choice == "2":
                overwrite = True
                logger.info(f"{Fore.YELLOW}🔄 모드: 덮어쓰기\n")
            else:
                overwrite = False
                logger.info(f"{Fore.GREEN}➕ 모드: 새 파일만 생성\n")
            
            return (selected, overwrite)
        else:
            logger.error(f"{Fore.RED}❌ 잘못된 번호입니다.")
            return None
            
    except ValueError:
        logger.error(f"{Fore.RED}❌ 숫자를 입력해주세요.")
        return None
    except KeyboardInterrupt:
        logger.info(f"\n{Fore.YELLOW}👋 취소되었습니다.")
        return None


def main():
    """메인 함수"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='YouTube Shorts 비디오 생성',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  # 프로젝트 선택 메뉴
  python main.py
  
  # 특정 세션 지정
  python main.py "data/251115 japanfood"
  
  # 이미지 추출 건너뛰기
  python main.py "data/251115 japanfood" --no-extract
  
  # 기존 파일 덮어쓰기
  python main.py "data/251115 japanfood" --overwrite
  
  # 특정 Scene만 생성
  python main.py "data/251115 japanfood" --scenes 1 2
  
  # Scene 1 덮어쓰기
  python main.py "data/251115 japanfood" --scenes 1 --overwrite
        """
    )
    
    parser.add_argument(
        'session_path',
        type=str,
        nargs='?',
        default=None,
        help='세션 경로 (예: data/251115 japanfood). 없으면 선택 메뉴 표시'
    )
    
    parser.add_argument(
        '--no-extract',
        action='store_true',
        help='이미지 추출 건너뛰기'
    )
    
    parser.add_argument(
        '--overwrite',
        action='store_true',
        help='기존 파일 덮어쓰기 (이미지, 비디오 모두)'
    )
    
    parser.add_argument(
        '--scenes',
        type=int,
        nargs='+',
        help='처리할 Scene 번호 (예: 1 2 3)'
    )
    
    args = parser.parse_args()
    
    # 세션 경로와 덮어쓰기 옵션 결정
    if args.session_path:
        # 명시적으로 지정된 경로 사용
        session_path = Path(args.session_path)
        overwrite = args.overwrite
    else:
        # 프로젝트 선택 메뉴 표시
        result = select_project()
        
        if result is None:
            return
        
        session_path, overwrite = result
    
    if not session_path.exists():
        logger.error(f"{Fore.RED}❌ 세션 경로 없음: {session_path}")
        return
    
    try:
        # 메인 클래스 초기화
        main_pipeline = ShortsVideoMain(session_path)
        
        # 전체 파이프라인 실행
        results = main_pipeline.run_full_pipeline(
            extract_images=not args.no_extract,
            overwrite=overwrite,
            scenes=args.scenes
        )
        
        # 결과 확인
        success_count = sum(1 for v in results.values() if v is not None)
        
        if success_count > 0:
            logger.info(f"\n{Fore.GREEN}✅ 모든 작업 완료! ({success_count}개 성공)")
        else:
            logger.error(f"\n{Fore.RED}❌ 모든 작업 실패")
        
    except Exception as e:
        logger.error(f"{Fore.RED}❌ 실행 오류: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
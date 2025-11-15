"""
YouTube 영어 콘텐츠 제작 파이프라인
- 썸네일 추출 (PowerPoint → JPG)
- 영상 병합 (인트로 + 자막O + 따라하기 + 자막X + 아웃트로 + BGM)
- 메타데이터 생성 (제목, 설명, 태그, 타임스탬프, BGM 크레딧)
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
        logging.FileHandler(log_dir / 'pipeline.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class ContentPipeline:
    """YouTube 콘텐츠 제작 전체 파이프라인"""
    
    def __init__(self, session_path: Path, overwrite_thumbnail: bool = False, 
                 overwrite_video: bool = False, overwrite_metadata: bool = False):
        """
        초기화
        
        Args:
            session_path: 세션 데이터 경로
            overwrite_thumbnail: 썸네일 덮어쓰기 여부
            overwrite_video: 영상 덮어쓰기 여부
            overwrite_metadata: 메타데이터 덮어쓰기 여부
        """
        self.session_path = Path(session_path)
        self.overwrite_thumbnail = overwrite_thumbnail
        self.overwrite_video = overwrite_video
        self.overwrite_metadata = overwrite_metadata
        
        # 각 단계의 결과 저장
        self.results = {
            'thumbnail': False,
            'video_merge': False,
            'metadata': False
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
        
        # video 폴더 확인
        video_dir = self.session_path / "video"
        if not video_dir.exists():
            logger.error(f"video 폴더가 존재하지 않습니다: {video_dir}")
            return False
        
        # 필수 비디오 파일 확인
        required_videos = ['with_subtitle_video.mp4', 'no_subtitle_video.mp4']
        missing_videos = []
        
        for video_name in required_videos:
            video_path = video_dir / video_name
            if not video_path.exists():
                missing_videos.append(video_name)
        
        if missing_videos:
            logger.warning(f"누락된 비디오: {missing_videos}")
            logger.info("파이프라인을 계속 진행하지만 영상 병합이 실패할 수 있습니다")
        
        logger.info(f"✅ 세션 확인 완료: {self.session_path.name}")
        return True
    
    def step1_extract_thumbnail(self) -> bool:
        """Step 1: 썸네일 추출"""
        step_name = "썸네일 추출"
        self._print_step(1, step_name)
        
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
                # 덮어쓰기를 선택했으면 기존 파일 삭제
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
                overwrite=True  # 이미 삭제했으므로 항상 True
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
    
    def step2_merge_videos(self) -> bool:
        """Step 2: 영상 병합 (BGM 포함)"""
        step_name = "영상 병합"
        self._print_step(2, step_name)
        
        # 기존 영상 확인
        final_video_path = self.session_path / "video/final.mp4"
        if final_video_path.exists():
            if not self.overwrite_video:
                logger.info(f"✅ 최종 영상이 이미 존재합니다: {final_video_path.name}")
                file_size_mb = final_video_path.stat().st_size / (1024 * 1024)
                logger.info(f"   크기: {file_size_mb:.1f} MB")
                logger.info(f"⏭️  영상 병합을 건너뜁니다")
                self.step_times[step_name] = 0
                return True
            else:
                # 덮어쓰기를 선택했으면 기존 파일 삭제
                logger.info(f"🔄 기존 영상을 삭제하고 다시 생성합니다...")
                try:
                    final_video_path.unlink()
                    logger.info(f"   삭제 완료: {final_video_path.name}")
                except Exception as e:
                    logger.warning(f"   파일 삭제 실패: {e}")
        
        step_start = datetime.now()
        
        try:
            # video_merger 모듈 임포트 (Final_video 폴더에서)
            final_video_dir = Path(__file__).parent / 'Final_video'
            if str(final_video_dir) not in sys.path:
                sys.path.insert(0, str(final_video_dir))
            
            from video_merger import VideoMerger
            
            # 영상 병합 실행
            logger.info(f"영상 병합을 시작합니다...")
            merger = VideoMerger(str(self.session_path))
            result = merger.merge_videos()
            
            success = result is not None
            
            if success:
                final_video = Path(result)
                file_size_mb = final_video.stat().st_size / (1024 * 1024)
                logger.info(f"✅ 최종 영상 생성 완료: {file_size_mb:.1f} MB")
                logger.info(f"🎵 사용된 BGM: {sorted(merger.used_bgm_numbers)}")
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, success, elapsed)
            
            return success
            
        except Exception as e:
            logger.error(f"❌ 영상 병합 실패: {e}")
            import traceback
            traceback.print_exc()
            
            elapsed = (datetime.now() - step_start).total_seconds()
            self.step_times[step_name] = elapsed
            self._print_result(step_name, False, elapsed)
            
            return False
    
    def step3_generate_metadata(self) -> bool:
        """Step 3: 메타데이터 생성"""
        step_name = "메타데이터 생성"
        self._print_step(3, step_name)
        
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
                # 덮어쓰기를 선택했으면 기존 파일들 삭제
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
            
            from metadata_generator import generate_metadata_for_session
            
            # 메타데이터 생성 실행
            logger.info(f"메타데이터 생성을 시작합니다...")
            success = generate_metadata_for_session(str(self.session_path))
            
            if success:
                if metadata_path.exists():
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
    
    def verify_outputs(self) -> Dict[str, bool]:
        """생성된 최종 파일들 확인"""
        logger.info(f"\n{Fore.CYAN}📋 출력 파일 확인 중...")
        
        output_files = {
            'thumbnail.jpg': self.session_path / 'thumbnail.jpg',
            'video/final.mp4': self.session_path / 'video/final.mp4',
            'youtube_upload.yaml': self.session_path / 'youtube_upload.yaml',
            'timestamps.json': self.session_path / 'timestamps.json',
        }
        
        results = {}
        
        for filename, filepath in output_files.items():
            exists = filepath.exists()
            results[filename] = exists
            
            if exists:
                file_size = filepath.stat().st_size
                if filename.endswith('.mp4'):
                    size_str = f"{file_size / (1024*1024):.1f} MB"
                elif filename.endswith('.jpg'):
                    size_str = f"{file_size / 1024:.1f} KB"
                else:
                    size_str = f"{file_size / 1024:.1f} KB"
                
                status = f"{Fore.GREEN}✅"
                logger.info(f"  {status} {filename:25s} {size_str:>15s}")
            else:
                status = f"{Fore.YELLOW}⚠️" if filename in ['timestamps.json'] else f"{Fore.RED}❌"
                logger.info(f"  {status} {filename:25s} {'없음':>15s}")
        
        return results
    
    def print_summary(self):
        """파이프라인 실행 결과 요약"""
        self._print_header("파이프라인 실행 요약")
        
        total_time = sum(self.step_times.values())
        
        print(f"{Fore.CYAN}세션: {Fore.WHITE}{self.session_path.name}")
        print(f"{Fore.CYAN}총 실행 시간: {Fore.WHITE}{total_time:.1f}초 ({total_time/60:.1f}분)\n")
        
        print(f"{Fore.YELLOW}단계별 결과:")
        for i, (step_name, success) in enumerate(self.results.items(), 1):
            status = f"{Fore.GREEN}✅ 성공" if success else f"{Fore.RED}❌ 실패"
            time_str = f"{self.step_times.get(step_name, 0):.1f}초"
            print(f"  {i}. {step_name:20s} {status:20s} ({time_str})")
        
        # 전체 성공 여부
        all_success = all(self.results.values())
        
        if all_success:
            print(f"\n{Fore.GREEN}{'='*70}")
            print(f"{Fore.GREEN}🎉 파이프라인이 성공적으로 완료되었습니다! 🎉")
            print(f"{Fore.GREEN}{'='*70}\n")
        else:
            print(f"\n{Fore.RED}{'='*70}")
            print(f"{Fore.RED}⚠️  파이프라인이 오류와 함께 완료되었습니다")
            print(f"{Fore.RED}{'='*70}\n")
        
        # 출력 파일 상태
        print(f"\n{Fore.CYAN}출력 파일 상태:")
        output_results = self.verify_outputs()
        
        # YouTube 업로드 준비 상태
        ready_for_upload = (
            output_results.get('video/final.mp4', False) and
            output_results.get('thumbnail.jpg', False)
        )
        
        print(f"\n{Fore.CYAN}YouTube 업로드 준비: ", end='')
        if ready_for_upload:
            print(f"{Fore.GREEN}✅ 준비 완료")
            print(f"\n{Fore.GREEN}YouTube에 업로드할 수 있습니다!")
            print(f"{Fore.WHITE}  영상: {self.session_path / 'video/final.mp4'}")
            print(f"{Fore.WHITE}  썸네일: {self.session_path / 'thumbnail.jpg'}")
        else:
            print(f"{Fore.RED}❌ 준비 안됨")
            print(f"{Fore.YELLOW}업로드에 필요한 파일이 누락되었습니다")
    
    def run(self) -> bool:
        """전체 파이프라인 실행"""
        self.start_time = datetime.now()
        
        self._print_header("YouTube 콘텐츠 제작 파이프라인")
        
        print(f"{Fore.CYAN}세션: {Fore.WHITE}{self.session_path}")
        print(f"{Fore.CYAN}시작 시간: {Fore.WHITE}{self.start_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        # 세션 확인
        if not self.verify_session():
            logger.error("❌ 세션 확인 실패. 파이프라인을 중단합니다.")
            return False
        
        # Step 1: 썸네일 추출
        self.results['thumbnail'] = self.step1_extract_thumbnail()
        
        # Step 2: 영상 병합 (필수)
        self.results['video_merge'] = self.step2_merge_videos()
        if not self.results['video_merge']:
            logger.error("❌ 영상 병합 실패. 파이프라인을 계속할 수 없습니다.")
            self.print_summary()
            return False
        
        # Step 3: 메타데이터 생성
        self.results['metadata'] = self.step3_generate_metadata()
        
        # 최종 요약
        self.print_summary()
        
        # 모든 단계 성공 여부 반환
        return all(self.results.values())


def find_all_projects() -> List[Path]:
    """data 폴더에서 script.json이 있는 모든 프로젝트 찾기"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        logger.error("data 폴더를 찾을 수 없습니다")
        return []
    
    projects = []
    for item in data_dir.iterdir():
        if item.is_dir() and item.name != '.gitkeep':
            script_file = item / "script.json"
            if script_file.exists():
                projects.append(item)
    
    # 이름순 정렬
    projects.sort(key=lambda x: x.name)
    
    return projects


def select_project_interactive() -> Optional[Path]:
    """대화형 프로젝트 선택"""
    projects = find_all_projects()
    
    if not projects:
        logger.error("data 폴더에서 프로젝트를 찾을 수 없습니다")
        print(f"\n{Fore.RED}❌ 프로젝트를 찾을 수 없습니다!")
        print(f"{Fore.YELLOW}프로젝트 폴더에는 'script.json' 파일이 있어야 합니다.")
        return None
    
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}사용 가능한 프로젝트")
    print(f"{Fore.CYAN}{'='*70}\n")
    
    # 프로젝트 목록 표시
    for idx, project in enumerate(projects, 1):
        # 프로젝트 정보 로드
        script_file = project / "script.json"
        topic_file = project / "topic_info.yaml"
        
        project_info = f"{Fore.WHITE}[{idx}] {Fore.GREEN}{project.name}"
        
        # 토픽 제목 가져오기
        if topic_file.exists():
            try:
                import yaml
                with open(topic_file, 'r', encoding='utf-8') as f:
                    topic_data = yaml.safe_load(f)
                    if topic_data and 'topic' in topic_data:
                        title = topic_data['topic'].get('title', '')
                        if title:
                            project_info += f" - {Fore.CYAN}{title}"
            except:
                pass
        
        # 파일 상태 확인
        status_flags = []
        if (project / "thumbnail.jpg").exists():
            status_flags.append(f"{Fore.GREEN}📷")
        if (project / "video/final.mp4").exists():
            status_flags.append(f"{Fore.GREEN}🎬")
        if (project / "youtube_upload.yaml").exists():
            status_flags.append(f"{Fore.GREEN}📋")
        
        if status_flags:
            project_info += f" {' '.join(status_flags)}"
        
        print(f"  {project_info}")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    
    # 사용자 입력
    while True:
        try:
            choice = input(f"\n{Fore.YELLOW}프로젝트 번호를 선택하세요 (1-{len(projects)}, 또는 'q'로 종료): {Fore.WHITE}").strip()
            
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


def ask_overwrite_options(session_path: Path) -> Dict[str, bool]:
    """기존 파일이 있을 때 덮어쓰기 옵션 물어보기"""
    options = {
        'thumbnail': False,
        'video': False,
        'metadata': False
    }
    
    # 기존 파일 확인
    existing_files = {
        'thumbnail': (session_path / "thumbnail.jpg").exists(),
        'video': (session_path / "video/final.mp4").exists(),
        'metadata': (session_path / "youtube_upload.yaml").exists()
    }
    
    has_existing = any(existing_files.values())
    
    if not has_existing:
        print(f"\n{Fore.CYAN}ℹ️  기존 출력 파일이 없습니다. 모든 파일을 생성합니다.")
        return options
    
    print(f"\n{Fore.YELLOW}{'='*70}")
    print(f"{Fore.YELLOW}기존 파일 발견")
    print(f"{Fore.YELLOW}{'='*70}\n")
    
    if existing_files['thumbnail']:
        thumbnail_path = session_path / "thumbnail.jpg"
        size_kb = thumbnail_path.stat().st_size / 1024
        print(f"  {Fore.GREEN}✅ thumbnail.jpg {Fore.WHITE}({size_kb:.1f} KB)")
    
    if existing_files['video']:
        video_path = session_path / "video/final.mp4"
        size_mb = video_path.stat().st_size / (1024 * 1024)
        print(f"  {Fore.GREEN}✅ final.mp4 {Fore.WHITE}({size_mb:.1f} MB)")
    
    if existing_files['metadata']:
        metadata_path = session_path / "youtube_upload.yaml"
        size_kb = metadata_path.stat().st_size / 1024
        print(f"  {Fore.GREEN}✅ youtube_upload.yaml {Fore.WHITE}({size_kb:.1f} KB)")
    
    print(f"\n{Fore.CYAN}{'─'*70}")
    print(f"{Fore.CYAN}덮어쓰기 옵션:")
    print(f"  [1] 모든 기존 파일 유지 (있으면 건너뛰기)")
    print(f"  [2] 모든 파일 재생성 (전부 덮어쓰기)")
    print(f"  [3] 개별 선택 (파일별로 선택)")
    print(f"{Fore.CYAN}{'─'*70}")
    
    while True:
        try:
            choice = input(f"\n{Fore.YELLOW}옵션을 선택하세요 (1-3): {Fore.WHITE}").strip()
            
            if choice == '1':
                print(f"{Fore.GREEN}✅ 기존 파일을 유지하고 있으면 건너뜁니다")
                return options
            
            elif choice == '2':
                print(f"{Fore.GREEN}✅ 모든 파일을 재생성합니다")
                return {
                    'thumbnail': existing_files['thumbnail'],
                    'video': existing_files['video'],
                    'metadata': existing_files['metadata']
                }
            
            elif choice == '3':
                print(f"\n{Fore.CYAN}개별 선택:")
                
                if existing_files['thumbnail']:
                    response = input(f"  {Fore.YELLOW}thumbnail.jpg를 덮어쓰시겠습니까? (y/N): {Fore.WHITE}").strip().lower()
                    options['thumbnail'] = response == 'y'
                
                if existing_files['video']:
                    response = input(f"  {Fore.YELLOW}final.mp4를 덮어쓰시겠습니까? (y/N): {Fore.WHITE}").strip().lower()
                    options['video'] = response == 'y'
                
                if existing_files['metadata']:
                    response = input(f"  {Fore.YELLOW}youtube_upload.yaml를 덮어쓰시겠습니까? (y/N): {Fore.WHITE}").strip().lower()
                    options['metadata'] = response == 'y'
                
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
        description='YouTube 콘텐츠 제작 파이프라인',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예제:
  # 대화형 모드 (프로젝트 선택 + 덮어쓰기 옵션)
  python pipeline.py
  
  # 특정 프로젝트 지정
  python pipeline.py --project test
  
  # 모든 파일 덮어쓰기
  python pipeline.py --project test --overwrite-all
  
  # 특정 파일만 덮어쓰기
  python pipeline.py --project test --overwrite-thumbnail --overwrite-video
        """
    )
    
    parser.add_argument(
        '--project',
        type=str,
        help='프로젝트 이름 (지정하지 않으면 대화형 선택)'
    )
    
    parser.add_argument(
        '--overwrite-all',
        action='store_true',
        help='모든 기존 파일 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-thumbnail',
        action='store_true',
        help='썸네일 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-video',
        action='store_true',
        help='영상 덮어쓰기'
    )
    
    parser.add_argument(
        '--overwrite-metadata',
        action='store_true',
        help='메타데이터 덮어쓰기'
    )
    
    parser.add_argument(
        '--non-interactive',
        action='store_true',
        help='비대화형 모드 (프롬프트 없이 실행)'
    )
    
    args = parser.parse_args()
    
    # 프로젝트 선택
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
    
    # 덮어쓰기 옵션 결정
    if args.non_interactive:
        # 비대화형 모드: 커맨드라인 인자 사용
        overwrite_options = {
            'thumbnail': args.overwrite_all or args.overwrite_thumbnail,
            'video': args.overwrite_all or args.overwrite_video,
            'metadata': args.overwrite_all or args.overwrite_metadata
        }
    else:
        # 대화형 모드: 사용자에게 물어보기
        if args.overwrite_all:
            overwrite_options = {
                'thumbnail': True,
                'video': True,
                'metadata': True
            }
            print(f"\n{Fore.CYAN}ℹ️  덮어쓰기 모드: 모든 파일을 재생성합니다")
        elif any([args.overwrite_thumbnail, args.overwrite_video, args.overwrite_metadata]):
            overwrite_options = {
                'thumbnail': args.overwrite_thumbnail,
                'video': args.overwrite_video,
                'metadata': args.overwrite_metadata
            }
            print(f"\n{Fore.CYAN}ℹ️  덮어쓰기 모드: 커맨드라인 옵션 사용")
        else:
            overwrite_options = ask_overwrite_options(session_path)
    
    # 파이프라인 실행
    pipeline = ContentPipeline(
        session_path=session_path,
        overwrite_thumbnail=overwrite_options['thumbnail'],
        overwrite_video=overwrite_options['video'],
        overwrite_metadata=overwrite_options['metadata']
    )
    
    success = pipeline.run()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
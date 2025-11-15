#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Whisper를 사용한 영어 자막 생성
최종 영상(final.mp4)에서 자막 추출
"""

import whisper
from pathlib import Path
import logging
import json

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


class SubtitleGenerator:
    """Whisper 기반 자막 생성기"""
    
    def __init__(self, session_path: str, model_size: str = "large-v3"):
        """
        초기화
        
        Args:
            session_path: 세션 폴더 경로 (예: data/World_attraction_3)
            model_size: Whisper 모델 크기 (tiny, base, small, medium, large, large-v3)
        """
        self.session_path = Path(session_path)
        self.video_path = self.session_path / "video" / "final.mp4"
        self.output_dir = self.session_path / "subtitles"
        
        # 영상 파일 확인
        if not self.video_path.exists():
            raise FileNotFoundError(f"영상 파일을 찾을 수 없습니다: {self.video_path}")
        
        # 출력 디렉토리 생성
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.model_size = model_size
        self.model = None
        
        # 출력 파일 경로
        self.srt_file = self.output_dir / "final_en.srt"
        self.json_file = self.output_dir / "subtitle_data.json"
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Subtitle Generator 초기화")
        logger.info(f"{'='*60}")
        logger.info(f"세션: {self.session_path.name}")
        logger.info(f"영상: {self.video_path.name}")
        logger.info(f"모델: {model_size}")
        logger.info(f"출력: {self.output_dir}")
    
    def load_model(self):
        """Whisper 모델 로드"""
        if self.model is None:
            logger.info(f"\nWhisper 모델 로드 중: {self.model_size}")
            logger.info("(처음 실행 시 모델 다운로드로 시간이 걸릴 수 있습니다)")
            self.model = whisper.load_model(self.model_size)
            logger.info("✅ 모델 로드 완료")
    
    def generate_subtitle(self) -> dict:
        """
        영어 자막 생성
        
        Returns:
            Whisper 결과 딕셔너리
        """
        # 기존 파일 확인
        if self.srt_file.exists():
            logger.info(f"\n기존 영어 자막 발견: {self.srt_file.name}")
            response = input("다시 생성하시겠습니까? (y/N): ").strip().lower()
            if response != 'y':
                logger.info("기존 자막을 사용합니다.")
                return self._load_json_data()
        
        # 모델 로드
        self.load_model()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Whisper 자막 추출 시작")
        logger.info(f"{'='*60}")
        logger.info(f"영상: {self.video_path}")
        logger.info("언어: English")
        logger.info("(이 작업은 몇 분 정도 걸릴 수 있습니다...)\n")
        
        # Whisper 실행
        result = self.model.transcribe(
            str(self.video_path),
            language='en',
            task='transcribe',
            verbose=True,
            word_timestamps=False
        )
        
        logger.info(f"\n✅ Whisper 추출 완료!")
        logger.info(f"   세그먼트 수: {len(result['segments'])}개")
        logger.info(f"   전체 길이: {result['segments'][-1]['end']:.1f}초")
        
        return result
    
    def save_as_srt(self, result: dict):
        """SRT 파일로 저장"""
        segments = result['segments']
        
        with open(self.srt_file, 'w', encoding='utf-8') as f:
            for i, seg in enumerate(segments, 1):
                start = self._format_timestamp(seg['start'])
                end = self._format_timestamp(seg['end'])
                text = seg['text'].strip()
                
                f.write(f"{i}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")
        
        logger.info(f"\n✅ SRT 파일 저장: {self.srt_file.name}")
    
    def save_as_json(self, result: dict):
        """JSON 파일로 저장 (전체 데이터 보존)"""
        with open(self.json_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✅ JSON 파일 저장: {self.json_file.name}")
    
    def _load_json_data(self) -> dict:
        """기존 JSON 데이터 로드"""
        if self.json_file.exists():
            with open(self.json_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _format_timestamp(self, seconds: float) -> str:
        """SRT 타임스탬프 형식으로 변환"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def run(self) -> bool:
        """자막 생성 실행"""
        try:
            # 1. Whisper로 자막 추출
            result = self.generate_subtitle()
            
            if not result:
                return False
            
            # 2. SRT 파일 저장
            self.save_as_srt(result)
            
            # 3. JSON 파일 저장
            self.save_as_json(result)
            
            logger.info(f"\n{'='*60}")
            logger.info(f"✅ 영어 자막 생성 완료!")
            logger.info(f"{'='*60}")
            logger.info(f"SRT: {self.srt_file}")
            logger.info(f"JSON: {self.json_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"\n❌ 오류 발생: {e}")
            import traceback
            traceback.print_exc()
            return False


def find_latest_project():
    """data 폴더에서 가장 최근 프로젝트 찾기"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        return None
    
    # script.json이 있는 프로젝트만
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            script_file = folder / "script.json"
            video_file = folder / "video" / "final.mp4"
            if script_file.exists() and video_file.exists():
                projects.append(folder)
    
    if not projects:
        return None
    
    # 가장 최근 수정된 프로젝트
    projects.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return projects[0]


def select_project_interactive():
    """대화형 프로젝트 선택"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        print("❌ data 폴더가 없습니다")
        return None
    
    # 유효한 프로젝트 찾기
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            script_file = folder / "script.json"
            video_file = folder / "video" / "final.mp4"
            if script_file.exists() and video_file.exists():
                projects.append(folder)
    
    if not projects:
        print("❌ 유효한 프로젝트가 없습니다 (script.json과 final.mp4 필요)")
        return None
    
    if len(projects) == 1:
        print(f"✅ 프로젝트 자동 선택: {projects[0].name}")
        return projects[0]
    
    # 여러 프로젝트가 있으면 선택
    print("\n📁 사용 가능한 프로젝트:")
    for i, proj in enumerate(projects, 1):
        print(f"  {i}. {proj.name}")
    
    while True:
        try:
            choice = input(f"\n프로젝트 선택 (1-{len(projects)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                return projects[idx]
            else:
                print("잘못된 번호입니다")
        except (ValueError, KeyboardInterrupt):
            return None


def main():
    """메인 실행 함수"""
    import sys
    
    # 모델은 항상 large-v3 고정
    model_size = "large-v3"
    
    # session_path 결정
    if len(sys.argv) >= 2:
        # 커맨드라인 인자로 지정
        session_path = Path(sys.argv[1])
    else:
        # 대화형 선택
        session_path = select_project_interactive()
        if not session_path:
            print("\n프로젝트가 선택되지 않았습니다")
            sys.exit(0)
    
    try:
        generator = SubtitleGenerator(session_path, model_size)
        success = generator.run()
        
        sys.exit(0 if success else 1)
    
    except Exception as e:
        print(f"\n오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
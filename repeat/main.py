#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
메인 파이프라인 - 영어 영상 제작 프로세스
1. 세그먼트 영상 생성
2. 영상 병합
"""

import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(str(Path(__file__).parent))

from segment_video_creator import SegmentVideoCreator
from video_merger import VideoMerger


class EnglishVideoPipeline:
    """영어 영상 제작 파이프라인"""
    
    def __init__(self, data_root: str = "data"):
        """
        Args:
            data_root: 데이터 루트 경로
        """
        self.data_root = Path(__file__).parent.parent / data_root
        print(f"영어 영상 제작 파이프라인 초기화")
        print(f"데이터 경로: {self.data_root}")
    
    def scan_sessions(self) -> list:
        """처리 가능한 세션 스캔"""
        print("\n세션 스캔 중...")
        
        sessions = []
        
        if not self.data_root.exists():
            print(f"데이터 폴더가 없습니다: {self.data_root}")
            return sessions
        
        for session_dir in self.data_root.iterdir():
            if session_dir.is_dir():
                session_info = self._analyze_session(session_dir)
                if session_info:
                    sessions.append(session_info)
        
        # 이름순 정렬
        sessions.sort(key=lambda x: x['name'])
        
        print(f"{len(sessions)}개 세션 발견")
        return sessions
    
    def _analyze_session(self, session_dir: Path) -> dict:
        """세션 분석"""
        try:
            # 필수 파일 확인
            script_file = session_dir / "script.json"
            images_dir = session_dir / "images"
            audio_dir = session_dir / "audio"
            video_dir = session_dir / "video"
            
            if not script_file.exists():
                return None
            
            # 오디오 파일 확인
            has_audio = audio_dir.exists() and list(audio_dir.glob("scene_*_s*.mp3"))
            audio_count = len(list(audio_dir.glob("scene_*_s*.mp3"))) if has_audio else 0
            
            # 이미지 파일 수
            image_count = len(list(images_dir.glob("scene_*.png"))) if images_dir.exists() else 0
            
            # 세그먼트 확인
            segments_dir = video_dir / "segments"
            segment_count = len(list(segments_dir.glob("scene_*.mp4"))) if segments_dir.exists() else 0
            
            # 최종 영상 확인
            final_video = video_dir / "repeat_with_subtitle.mp4"
            has_final_video = final_video.exists()
            
            return {
                'name': session_dir.name,
                'path': session_dir,
                'has_script': script_file.exists(),
                'has_images': images_dir.exists(),
                'image_count': image_count,
                'has_audio': has_audio,
                'audio_count': audio_count,
                'segment_count': segment_count,
                'has_final_video': has_final_video
            }
            
        except Exception as e:
            print(f"세션 분석 실패 {session_dir.name}: {e}")
            return None
    
    def display_sessions(self, sessions: list):
        """세션 목록 표시"""
        print(f"\n{'='*60}")
        print("처리 가능한 세션 목록")
        print(f"{'='*60}")
        
        for i, session in enumerate(sessions, 1):
            print(f"\n[{i}] {session['name']}")
            print(f"    스크립트: {'✅' if session['has_script'] else '❌'}")
            print(f"    이미지: {session['image_count']}개")
            print(f"    오디오: {session['audio_count']}개")
            print(f"    세그먼트: {session['segment_count']}개")
            print(f"    최종 영상: {'✅' if session['has_final_video'] else '❌'}")
    
    def process_session(self, session: dict, force_recreate: bool = False) -> bool:
        """세션 전체 처리 (2단계)"""
        session_path = str(session['path'])
        
        print(f"\n{'='*60}")
        print(f"세션 처리: {session['name']}")
        print(f"{'='*60}")
        
        # 강제 재생성 여부 확인
        if not force_recreate and session['has_final_video']:
            print(f"\n이미 완료된 세션입니다.")
            print(f"처리 옵션:")
            print(f"  1. 건너뛰기")
            print(f"  2. 강제 재생성")
            
            while True:
                choice = input("선택하세요 (1-2): ").strip()
                if choice == "1":
                    print("   → 건너뜁니다.")
                    return True
                elif choice == "2":
                    force_recreate = True
                    print("   → 강제 재생성합니다.")
                    break
                else:
                    print("   1 또는 2를 입력하세요.")
        
        try:
            # 1단계: 세그먼트 영상 생성
            print(f"\n[1/2] 세그먼트 영상 생성")
            creator = SegmentVideoCreator(session_path)
            segment_paths = creator.create_all_segments(force_recreate=force_recreate)
            
            if not segment_paths:
                print(f"❌ 세그먼트 생성 실패")
                return False
            
            # 2단계: 영상 병합
            print(f"\n[2/2] 영상 병합")
            merger = VideoMerger(session_path)
            final_video = merger.merge_from_directory()
            
            if not final_video:
                print(f"❌ 영상 병합 실패")
                return False
            
            # 3단계: 세그먼트 파일 정리
            print(f"\n[정리] 세그먼트 파일 정리")
            creator.cleanup_segments()
            
            print(f"\n{'='*60}")
            print(f"✅ 영상 제작 완료!")
            print(f"{'='*60}")
            print(f"최종 영상: {final_video}")
            
            return True
            
        except Exception as e:
            print(f"\n❌ 처리 중 오류: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def run_interactive(self):
        """대화형 실행"""
        sessions = self.scan_sessions()
        
        if not sessions:
            print("처리 가능한 세션이 없습니다!")
            print("확인사항:")
            print("   - data/ 폴더에 세션이 있나요?")
            print("   - script.json 파일이 있나요?")
            print("   - audio/ 폴더에 오디오 파일들이 있나요?")
            print("   - images/ 폴더에 이미지 파일들이 있나요?")
            return False
        
        self.display_sessions(sessions)
        
        while True:
            try:
                print(f"\n{'='*40}")
                choice = input(f"세션 선택 (1-{len(sessions)}, a=전체, q=종료): ").strip().lower()
                
                if choice == 'q':
                    print("종료합니다.")
                    return True
                
                if choice == 'a':
                    # 전체 처리
                    print(f"\n전체 {len(sessions)}개 세션 처리 시작!")
                    
                    for i, session in enumerate(sessions, 1):
                        print(f"\n[{i}/{len(sessions)}] {session['name']} 처리 중...")
                        self.process_session(session, force_recreate=False)
                    
                    return True
                
                index = int(choice) - 1
                if 0 <= index < len(sessions):
                    session = sessions[index]
                    self.process_session(session)
                    return True
                else:
                    print(f"1-{len(sessions)} 사이의 숫자를 입력하세요.")
                    
            except ValueError:
                print("올바른 선택을 입력하세요.")
    
    def run_auto(self, session_name: str = None):
        """자동 실행"""
        sessions = self.scan_sessions()
        
        if session_name:
            # 특정 세션 처리
            session = next((s for s in sessions if s['name'] == session_name), None)
            if session:
                return self.process_session(session, force_recreate=True)
            else:
                print(f"세션을 찾을 수 없습니다: {session_name}")
                return False
        else:
            # 미완료 세션 자동 처리
            for session in sessions:
                if not session['has_final_video'] and session['has_audio']:
                    print(f"미완료 세션 발견: {session['name']}")
                    return self.process_session(session, force_recreate=True)
            
            print("처리할 세션이 없습니다.")
            return False


def main():
    """메인 실행 함수"""
    print("영어 영상 제작 파이프라인")
    print("=" * 60)
    print("프로세스:")
    print("1. 세그먼트 영상 생성 (각 문장별)")
    print("2. 영상 병합 (최종 완성)")
    print("=" * 60)
    
    try:
        pipeline = EnglishVideoPipeline()
        
        if len(sys.argv) > 1:
            # 명령줄 인자가 있으면 자동 실행
            session_name = sys.argv[1]
            success = pipeline.run_auto(session_name)
        else:
            # 대화형 실행
            success = pipeline.run_interactive()
        
        if success:
            print("\n✅ 작업 완료!")
            sys.exit(0)
        else:
            print("\n❌ 작업 실패!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n사용자에 의해 중단되었습니다.")
        sys.exit(0)
    except Exception as e:
        print(f"\n예상치 못한 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)


if __name__ == "__main__":
    main()
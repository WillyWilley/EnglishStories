#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WITH_SUB_VIDEO 메인 실행 파일
자막 있는 영상 제작 파이프라인
"""

import sys
import json
from pathlib import Path
from typing import Dict, List, Optional
import time

# 상위 디렉토리를 Python 경로에 추가
sys.path.append(str(Path(__file__).parent.parent))

from WITH_SUB_VIDEO.whisper_subtitle import WhisperSubtitleGenerator
from WITH_SUB_VIDEO.subtitle_overlay import SubtitleOverlay

class WithSubVideoPipeline:
    """자막 있는 영상 제작 파이프라인"""
    
    def __init__(self, data_root: str = "data"):
        """
        Args:
            data_root: 데이터 루트 경로
        """
        self.data_root = Path(data_root)
        print(f"🎬 자막 영상 제작 파이프라인 초기화")
        print(f"📁 데이터 경로: {self.data_root}")
    
    def scan_sessions(self) -> List[Dict]:
        """처리 가능한 세션 스캔"""
        print("\n🔍 세션 스캔 중...")
        
        sessions = []
        
        if not self.data_root.exists():
            print(f"❌ 데이터 폴더가 없습니다: {self.data_root}")
            return sessions
        
        # 세션 폴더들 찾기
        for session_dir in self.data_root.iterdir():
            if session_dir.is_dir() and session_dir.name != '.gitkeep':
                session_info = self._analyze_session(session_dir)
                if session_info:
                    sessions.append(session_info)
        
        # 이름순 정렬
        sessions.sort(key=lambda x: x['name'])
        
        print(f"✅ {len(sessions)}개 세션 발견")
        return sessions
    
    def _analyze_session(self, session_dir: Path) -> Optional[Dict]:
        """세션 분석"""
        try:
            # 필수 폴더 확인
            audio_dir = session_dir / "audio"
            video_dir = session_dir / "video"
            
            if not audio_dir.exists() or not video_dir.exists():
                return None
            
            # 필수 파일 확인
            audio_file = audio_dir / "merged_audio.mp3"
            video_file = video_dir / "no_subtitle_video.mp4"
            subtitle_video = video_dir / "with_subtitle_video.mp4"
            
            if not audio_file.exists() or not video_file.exists():
                return None
            
            session_info = {
                'name': session_dir.name,
                'path': session_dir,
                'has_audio': True,
                'has_video': True,
                'has_subtitle': subtitle_video.exists(),
                'audio_size': audio_file.stat().st_size / 1024 / 1024,
                'video_size': video_file.stat().st_size / 1024 / 1024,
                'subtitle_size': subtitle_video.stat().st_size / 1024 / 1024 if subtitle_video.exists() else 0
            }
            
            # 상태 결정
            if session_info['has_subtitle']:
                session_info['status'] = '✅ 완료'
            else:
                session_info['status'] = '🔵 대기'
            
            return session_info
            
        except Exception as e:
            print(f"⚠️ 세션 분석 실패 {session_dir.name}: {e}")
            return None
    
    def display_sessions(self, sessions: List[Dict]):
        """세션 목록 표시"""
        print(f"\n{'='*70}")
        print("📋 처리 가능한 세션 목록")
        print(f"{'='*70}")
        
        for i, session in enumerate(sessions, 1):
            print(f"\n[{i}] {session['name']}")
            print(f"    📊 상태: {session['status']}")
            print(f"    🎵 오디오: {session['audio_size']:.1f}MB")
            print(f"    🎬 비디오: {session['video_size']:.1f}MB")
            if session['has_subtitle']:
                print(f"    📝 자막: {session['subtitle_size']:.1f}MB ✅")
            else:
                print(f"    📝 자막: 없음 ⏳")
    
    def process_session(self, session: Dict, force_overwrite: bool = False) -> bool:
        """세션 처리
        
        Args:
            session: 세션 정보
            force_overwrite: 기존 자막 덮어쓰기 여부
            
        Returns:
            성공 여부
        """
        session_path = session['path']
        
        # 이미 자막이 있는 경우
        if session['has_subtitle'] and not force_overwrite:
            print(f"⏭️ 이미 자막 영상이 있습니다. 건너뜁니다.")
            return True
        
        print(f"\n{'='*60}")
        print(f"🎬 세션 처리: {session['name']}")
        print(f"{'='*60}")
        
        try:
            # Step 1: Whisper 자막 생성
            print(f"\n📝 [1/2] Whisper 자막 생성")
            print(f"{'─'*50}")
            
            whisper_gen = WhisperSubtitleGenerator(session_path)
            subtitle_data = whisper_gen.generate_subtitles()
            
            if not subtitle_data:
                print("❌ Whisper 자막 생성 실패")
                return False
            
            print(f"✅ Whisper 자막 생성 완료!")
            
            # Step 2: 자막 오버레이
            print(f"\n🎬 [2/2] 자막 오버레이")
            print(f"{'─'*50}")
            
            overlay = SubtitleOverlay(session_path)
            
            # JSON이 있으면 SRT로 변환 (Whisper가 이미 만들었지만 재확인)
            audio_dir = session_path / "audio"
            json_file = audio_dir / "merged_audio_subtitles.json"
            srt_file = audio_dir / "merged_audio.srt"
            
            if json_file.exists() and not srt_file.exists():
                overlay.create_srt_from_json()
            
            # 자막 적용
            success = overlay.apply_subtitles()
            
            if success:
                print(f"\n{'='*60}")
                print(f"✅ 세션 처리 완료: {session['name']}")
                print(f"{'='*60}")
                return True
            else:
                print(f"\n{'='*60}")
                print(f"❌ 자막 오버레이 실패: {session['name']}")
                print(f"{'='*60}")
                return False
                
        except Exception as e:
            print(f"\n❌ 세션 처리 중 오류 발생: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def run_interactive(self):
        """대화형 실행"""
        # 세션 스캔
        sessions = self.scan_sessions()
        
        if not sessions:
            print("❌ 처리 가능한 세션이 없습니다!")
            print("💡 확인사항:")
            print("   - data/ 폴더에 세션이 있나요?")
            print("   - audio/ 폴더에 merged_audio.mp3가 있나요?")
            print("   - video/ 폴더에 no_subtitle_video.mp4가 있나요?")
            return False
        
        # 세션 목록 표시
        self.display_sessions(sessions)
        
        # 세션 선택
        while True:
            try:
                print(f"\n{'='*50}")
                print("선택 옵션:")
                print("  1-N: 세션 번호 선택")
                print("  a: 모든 세션 처리 (자막 없는 것만)")
                print("  q: 종료")
                
                choice = input("선택: ").strip().lower()
                
                if choice == 'q':
                    print("👋 종료합니다.")
                    return True
                
                if choice == 'a':
                    # 전체 세션 처리
                    print(f"\n🔥 전체 {len(sessions)}개 세션 처리 시작!")
                    total_success = 0
                    total_processed = 0
                    
                    for i, session in enumerate(sessions, 1):
                        # 자막이 이미 있으면 건너뛰기
                        if session['has_subtitle']:
                            print(f"\n⏭️ 세션 {i}/{len(sessions)}: {session['name']} - 이미 완료됨")
                            continue
                        
                        print(f"\n\n{'#'*60}")
                        print(f"세션 {i}/{len(sessions)}: {session['name']}")
                        print(f"{'#'*60}")
                        
                        if self.process_session(session, force_overwrite=False):
                            total_success += 1
                        total_processed += 1
                    
                    print(f"\n\n{'='*60}")
                    print(f"📊 전체 완료: {total_success}/{total_processed} 성공")
                    print(f"{'='*60}")
                    return True
                
                # 개별 세션 선택
                try:
                    index = int(choice) - 1
                    if 0 <= index < len(sessions):
                        session = sessions[index]
                        
                        # 덮어쓰기 확인
                        force_overwrite = False
                        if session['has_subtitle']:
                            print("⚠️ 이미 자막 영상이 있습니다. 덮어쓰시겠습니까? (y/n): ", end="")
                            if input().strip().lower() == 'y':
                                force_overwrite = True
                            else:
                                continue
                        
                        self.process_session(session, force_overwrite=force_overwrite)
                    else:
                        print(f"❌ 1-{len(sessions)} 사이의 숫자를 입력하세요.")
                        
                except ValueError:
                    print("❌ 올바른 선택을 입력하세요.")
                    
            except KeyboardInterrupt:
                print("\n\n👋 사용자에 의해 중단되었습니다.")
                return False
    
    def run_auto(self, session_name: Optional[str] = None):
        """자동 실행
        
        Args:
            session_name: 세션 이름 (None이면 최신 세션)
        """
        sessions = self.scan_sessions()
        
        if not sessions:
            print("❌ 처리할 세션이 없습니다.")
            return False
        
        # 세션 찾기
        if session_name:
            session = next((s for s in sessions if s['name'] == session_name), None)
            if not session:
                print(f"❌ 세션을 찾을 수 없습니다: {session_name}")
                return False
        else:
            # 자막 없는 첫 번째 세션 선택
            session = next((s for s in sessions if not s['has_subtitle']), None)
            if not session:
                print("❌ 처리할 세션이 없습니다. (모든 세션에 자막이 있음)")
                return False
        
        return self.process_session(session, force_overwrite=True)


def main():
    """메인 실행 함수"""
    print("🎬 WITH_SUB_VIDEO - 자막 영상 제작")
    print("=" * 60)
    
    try:
        # 파이프라인 생성
        pipeline = WithSubVideoPipeline()
        
        # 실행 모드 확인
        if len(sys.argv) > 1:
            # 명령줄 인자 파싱
            session_name = sys.argv[1] if len(sys.argv) > 1 else None
            
            print(f"🤖 자동 실행 모드")
            if session_name:
                print(f"📁 세션: {session_name}")
            
            success = pipeline.run_auto(session_name)
        else:
            # 대화형 실행
            print("💬 대화형 모드")
            success = pipeline.run_interactive()
        
        # 종료
        if success:
            print("\n✅ 작업 완료!")
            sys.exit(0)
        else:
            print("\n❌ 작업 실패!")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n👋 사용자에 의해 중단되었습니다.")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 예상치 못한 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
비디오 병합기 - 모든 세그먼트 비디오를 하나로 결합
"""

import subprocess
from pathlib import Path
from typing import List, Optional


class VideoMerger:
    """비디오 병합기"""
    
    def __init__(self, session_path: str):
        """
        Args:
            session_path: 세션 폴더 경로
        """
        self.session_path = Path(session_path)
        
        # 경로 설정
        self.segments_dir = self.session_path / "video" / "segments"
        self.output_dir = self.session_path / "video"
        
        # 출력 디렉토리 생성
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # FFmpeg 확인
        self._check_ffmpeg()
        
        print(f"비디오 병합기 초기화")
        print(f"   세션: {self.session_path.name}")
        print(f"   세그먼트: {self.segments_dir}")
        print(f"   출력: {self.output_dir}")
    
    def _check_ffmpeg(self):
        """FFmpeg 설치 확인"""
        try:
            subprocess.run(['ffmpeg', '-version'],
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         check=True)
        except:
            raise RuntimeError("FFmpeg가 설치되지 않았습니다")
    
    def get_segment_list(self) -> List[Path]:
        """세그먼트 파일 목록 가져오기 (순서대로)"""
        if not self.segments_dir.exists():
            print(f"세그먼트 디렉토리가 없습니다: {self.segments_dir}")
            return []
        
        # scene_XX_dialogue_YY_sZ.mp4 패턴 찾기
        segment_files = []
        
        # 모든 .mp4 파일 찾기
        all_files = list(self.segments_dir.glob("scene_*.mp4"))
        
        # 정렬 (scene_01_dialogue_01_s1, scene_01_dialogue_01_s2, ... 순)
        all_files.sort(key=lambda x: x.stem)
        
        for file in all_files:
            if file.exists():
                segment_files.append(file)
        
        return segment_files
    
    def merge_videos(self, segment_paths: List[Path], output_filename: str = "repeat_with_subtitle.mp4") -> Optional[Path]:
        """세그먼트 비디오들을 하나로 결합"""
        if not segment_paths:
            print("병합할 세그먼트가 없습니다")
            return None
        
        print(f"\n{'='*60}")
        print(f"비디오 병합 시작")
        print(f"{'='*60}")
        print(f"   세그먼트 수: {len(segment_paths)}개")
        
        # 출력 경로
        output_path = self.output_dir / output_filename
        
        # concat 파일 생성 (FFmpeg concat demuxer 사용)
        concat_file = self.output_dir / "concat_list.txt"
        
        try:
            with open(concat_file, 'w', encoding='utf-8') as f:
                for segment_path in segment_paths:
                    # Windows 경로를 Unix 형식으로 변환
                    unix_path = str(segment_path.resolve()).replace('\\', '/')
                    f.write(f"file '{unix_path}'\n")
            
            print(f"\n병합 목록 생성 완료: {len(segment_paths)}개 파일")
            
            # FFmpeg concat
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',  # 빠른 복사 (re-encoding 없음)
                str(output_path)
            ]
            
            print(f"\nFFmpeg 병합 시작...")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                cwd=str(self.session_path),
                timeout=300,  # 5분
                check=True
            )
            
            print(f"\n✅ 병합 완료: {output_path}")
            
            # 파일 크기 출력
            try:
                file_size = output_path.stat().st_size / 1024 / 1024
                print(f"   파일 크기: {file_size:.2f} MB")
            except:
                pass
            
            # concat 파일 삭제
            if concat_file.exists():
                concat_file.unlink()
            
            return output_path
            
        except subprocess.CalledProcessError as e:
            error_msg = getattr(e, 'stderr', '') or str(e)
            print(f"\n❌ FFmpeg 오류:")
            print(f"   {error_msg[:500]}")
            return None
        except subprocess.TimeoutExpired:
            print(f"\n❌ 병합 시간 초과 (300초)")
            return None
        except Exception as e:
            print(f"\n❌ 병합 실패: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def merge_from_directory(self, output_filename: str = "repeat_with_subtitle.mp4") -> Optional[Path]:
        """디렉토리에서 세그먼트를 찾아서 병합"""
        segment_paths = self.get_segment_list()
        
        if not segment_paths:
            print("병합할 세그먼트를 찾을 수 없습니다")
            return None
        
        print(f"\n발견된 세그먼트:")
        for i, path in enumerate(segment_paths[:10], 1):
            print(f"   {i}. {path.name}")
        if len(segment_paths) > 10:
            print(f"   ... 외 {len(segment_paths) - 10}개")
        
        return self.merge_videos(segment_paths, output_filename)


def main():
    """메인 실행 함수"""
    import sys
    
    if len(sys.argv) < 2:
        print("사용법: python video_merger.py <session_path>")
        print("예시: python video_merger.py data/test")
        return
    
    session_path = sys.argv[1]
    
    try:
        merger = VideoMerger(session_path)
        output_path = merger.merge_from_directory()
        
        if output_path:
            print(f"\n✅ 병합 완료!")
            sys.exit(0)
        else:
            print(f"\n❌ 병합 실패!")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
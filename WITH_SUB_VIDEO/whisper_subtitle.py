#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Whisper 자막 생성 모듈
OpenAI Whisper를 사용하여 오디오에서 자막 추출
"""

import subprocess
import json
import re
from pathlib import Path
import sys
from typing import Dict, List, Optional, Tuple

class WhisperSubtitleGenerator:
    """Whisper를 사용한 자막 생성"""
    
    def __init__(self, session_path: Path):
        """
        Args:
            session_path: 세션 폴더 경로 (예: data/test)
        """
        self.session_path = Path(session_path)
        
        # audio 폴더에 입력과 출력 모두 저장
        self.audio_dir = self.session_path / "audio"
        self.output_dir = self.audio_dir  # 같은 폴더에 출력
        
        # 출력 디렉토리 생성
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"🎵 Whisper 자막 생성기 초기화")
        print(f"📁 세션: {self.session_path.name}")
        print(f"📂 오디오 폴더: {self.audio_dir}")
    
    def generate_subtitles(self, audio_file: str = "merged_audio.mp3") -> Optional[Dict]:
        """
        Whisper로 자막 생성
        
        Args:
            audio_file: 오디오 파일명 (기본: merged_audio.mp3)
            
        Returns:
            자막 데이터 또는 None
        """
        audio_path = self.audio_dir / audio_file
        
        if not audio_path.exists():
            print(f"❌ 오디오 파일이 없습니다: {audio_path}")
            return None
        
        print(f"🤖 Whisper로 자막 생성 중: {audio_file}")
        
        # Whisper 명령어 구성
        whisper_cmd = self._get_whisper_command()
        
        # 출력 파일 이름 (확장자 제외)
        output_name = audio_path.stem
        
        # Python 모듈 방식인 경우 명령어 조정
        if isinstance(whisper_cmd, list):
            # whisper_cmd가 이미 [python, "-m", "whisper"] 형태
            cmd = whisper_cmd + [
                str(audio_path),
                "--language", "en",
                "--model", "base",
                "--output_format", "srt",
                "--output_dir", str(self.output_dir),
                "--verbose", "False"
            ]
        else:
            # whisper_cmd가 문자열인 경우 (직접 실행 파일)
            cmd = [
                whisper_cmd,
                str(audio_path),
                "--language", "en",
                "--model", "base",
                "--output_format", "srt",
                "--output_dir", str(self.output_dir),
                "--verbose", "False"
            ]
        
        try:
            print(f"🚀 실행 중...")
            print(f"📝 명령어: {' '.join(cmd if isinstance(cmd[0], str) else [str(c) for c in cmd])}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=300  # 5분 타임아웃
            )
            
            print("✅ Whisper 자막 생성 완료!")
            
            # SRT 파일 확인
            srt_file = self.output_dir / f"{output_name}.srt"
            if srt_file.exists():
                print(f"📝 SRT 파일 생성됨: {srt_file}")
                
                # JSON으로 변환
                json_data = self._parse_srt_to_json(srt_file)
                
                # JSON 저장
                json_file = self.output_dir / f"{output_name}_subtitles.json"
                with open(json_file, 'w', encoding='utf-8') as f:
                    json.dump(json_data, f, ensure_ascii=False, indent=2)
                
                print(f"📊 자막 개수: {json_data['subtitle_count']}개")
                print(f"⏱️ 총 길이: {json_data['total_duration']:.2f}초")
                
                return json_data
            else:
                print("❌ SRT 파일이 생성되지 않았습니다.")
                return None
                
        except subprocess.TimeoutExpired:
            print("⏰ Whisper 실행 시간 초과 (5분)")
            return None
        except subprocess.CalledProcessError as e:
            print(f"❌ Whisper 실행 실패: {e}")
            print(f"📄 에러 출력: {e.stderr}")
            print(f"📄 표준 출력: {e.stdout}")
            return None
        except FileNotFoundError as e:
            print(f"❌ 파일을 찾을 수 없습니다: {e}")
            print("❌ Whisper가 설치되지 않았거나 경로가 잘못되었습니다!")
            print("📥 설치: pip install openai-whisper")
            return None
        except Exception as e:
            print(f"❌ 예상치 못한 오류: {e}")
            return None
    
    def _get_whisper_command(self):
        """Whisper 명령어 찾기"""
        import platform
        
        # Python 모듈로 실행 시도
        python_exe = sys.executable
        python_module_cmd = [python_exe, "-m", "whisper"]
        
        try:
            # Python 모듈 방식 테스트
            test_cmd = python_module_cmd + ["--help"]
            result = subprocess.run(
                test_cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=10
            )
            print("✅ Python 모듈로 Whisper 실행")
            return python_module_cmd
        except subprocess.CalledProcessError:
            print("⚠️ Python 모듈 방식 실패, 다른 방법 시도...")
        except subprocess.TimeoutExpired:
            print("⚠️ Python 모듈 테스트 타임아웃")
        except Exception as e:
            print(f"⚠️ Python 모듈 테스트 실패: {e}")
        
        # Windows의 경우 직접 경로 시도
        if platform.system() == "Windows":
            possible_paths = [
                "whisper",
                "whisper.exe",
            ]
            
            for path in possible_paths:
                try:
                    test_cmd = [path, "--help"]
                    result = subprocess.run(
                        test_cmd,
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=10
                    )
                    print(f"✅ Whisper 찾음: {path}")
                    return path
                except:
                    continue
        
        # 마지막 시도: Python API 직접 사용
        try:
            import whisper
            print("✅ Whisper 모듈 import 성공, Python API 사용 가능")
            # 이 경우 generate_subtitles_with_api 메서드를 호출하도록 표시
            return "use_python_api"
        except ImportError:
            pass
        
        # 기본값 (실패할 가능성 높음)
        print("⚠️ Whisper 명령어를 찾을 수 없음, 기본값 사용")
        return "whisper"
    
    def generate_subtitles_with_api(self, audio_file: str = "merged_audio.mp3") -> Optional[Dict]:
        """Python API를 사용한 Whisper 자막 생성 (폴백 메서드)"""
        try:
            import whisper
            
            audio_path = self.audio_dir / audio_file
            
            if not audio_path.exists():
                print(f"❌ 오디오 파일이 없습니다: {audio_path}")
                return None
            
            print(f"🤖 Whisper Python API로 자막 생성 중: {audio_file}")
            print(f"🚀 모델 로드 중...")
            
            model = whisper.load_model("base")
            
            print(f"📝 자막 추출 중...")
            result = model.transcribe(
                str(audio_path),
                language="en",
                verbose=False
            )
            
            print("✅ Whisper 자막 생성 완료!")
            
            # SRT 형식으로 저장
            output_name = audio_path.stem
            srt_file = self.output_dir / f"{output_name}.srt"
            
            # SRT 생성
            self._save_result_as_srt(result, srt_file)
            
            # JSON으로 변환
            json_data = self._parse_srt_to_json(srt_file)
            
            # JSON 저장
            json_file = self.output_dir / f"{output_name}_subtitles.json"
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            print(f"📊 자막 개수: {json_data['subtitle_count']}개")
            print(f"⏱️ 총 길이: {json_data['total_duration']:.2f}초")
            
            return json_data
            
        except ImportError:
            print("❌ Whisper 모듈을 import할 수 없습니다!")
            print("📥 설치: pip install openai-whisper")
            return None
        except Exception as e:
            print(f"❌ Whisper API 실행 실패: {e}")
            return None
    
    def _save_result_as_srt(self, result: dict, srt_file: Path):
        """Whisper 결과를 SRT로 저장"""
        with open(srt_file, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(result['segments'], 1):
                # 시간 포맷
                start = self._seconds_to_srt_time(segment['start'])
                end = self._seconds_to_srt_time(segment['end'])
                
                # 텍스트 교정
                text = self._correct_text(segment['text'].strip())
                
                # SRT 형식으로 작성
                f.write(f"{i}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")
    
    def _correct_text(self, text: str) -> str:
        """텍스트 교정 (Willie -> Willy)"""
        # Willie를 Willy로 변경 (대소문자 구분 없이)
        text = re.sub(r'\bWillie\b', 'Willy', text, flags=re.IGNORECASE)
        # Leah를 Lia로 변경 (대소문자 구분 없이)
        text = re.sub(r'\bLeah\b', 'Lia', text, flags=re.IGNORECASE)
        return text
    
    def _parse_srt_to_json(self, srt_file: Path) -> Dict:
        """SRT 파일을 JSON으로 변환"""
        with open(srt_file, 'r', encoding='utf-8') as f:
            srt_content = f.read()
        
        subtitles = []
        blocks = srt_content.strip().split('\n\n')
        
        for block in blocks:
            if not block.strip():
                continue
            
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue
            
            try:
                # 번호
                index = int(lines[0])
                
                # 시간 파싱
                time_line = lines[1]
                start_time, end_time = self._parse_time_line(time_line)
                
                # 텍스트
                text = ' '.join(lines[2:]).strip()
                
                # 텍스트 교정 (Willie -> Willy)
                text = self._correct_text(text)
                
                subtitle = {
                    "index": index,
                    "start_time": start_time,
                    "end_time": end_time,
                    "duration": end_time - start_time,
                    "text": text,
                    "word_count": len(text.split())
                }
                
                subtitles.append(subtitle)
                
            except Exception as e:
                continue
        
        # SRT 파일도 교정된 내용으로 다시 저장
        self._save_corrected_srt(srt_file, subtitles)
        
        return {
            "audio_file": str(srt_file.stem),
            "language": "en",
            "total_duration": max(sub["end_time"] for sub in subtitles) if subtitles else 0,
            "subtitle_count": len(subtitles),
            "subtitles": subtitles
        }
    
    def _save_corrected_srt(self, srt_file: Path, subtitles: List[Dict]):
        """교정된 SRT 파일 저장"""
        srt_content = []
        
        for sub in subtitles:
            # 시간 포맷팅
            start = self._seconds_to_srt_time(sub["start_time"])
            end = self._seconds_to_srt_time(sub["end_time"])
            
            # SRT 블록 생성
            block = f"{sub['index']}\n{start} --> {end}\n{sub['text']}"
            srt_content.append(block)
        
        # 파일 저장
        with open(srt_file, 'w', encoding='utf-8') as f:
            f.write('\n\n'.join(srt_content) + '\n')
        
        print(f"✏️ 교정된 SRT 파일 저장: Willie -> Willy")
    
    def _seconds_to_srt_time(self, seconds: float) -> str:
        """초를 SRT 시간 형식으로 변환"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def _parse_time_line(self, time_line: str) -> Tuple[float, float]:
        """시간 라인 파싱"""
        time_pattern = r'(\d{2}):(\d{2}):(\d{2}),(\d{3})'
        times = re.findall(time_pattern, time_line)
        
        if len(times) != 2:
            raise ValueError(f"잘못된 시간 형식: {time_line}")
        
        start_time = self._time_to_seconds(times[0])
        end_time = self._time_to_seconds(times[1])
        
        return start_time, end_time
    
    def _time_to_seconds(self, time_tuple: Tuple[str, str, str, str]) -> float:
        """시간을 초로 변환"""
        hours, minutes, seconds, milliseconds = time_tuple
        return (int(hours) * 3600 + 
                int(minutes) * 60 + 
                int(seconds) + 
                int(milliseconds) / 1000)
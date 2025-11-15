"""
TTS 생성기 - Scene별 다른 음성 사용
가장 저렴한 eleven_turbo_v2_5 모델 사용
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
import subprocess
import os

# .env 파일 로드
print("\n" + "=" * 60)
print("🔧 TTS Generator 환경 설정 초기화")
print("=" * 60)

try:
    from dotenv import load_dotenv
    
    env_paths = [
        Path(r'C:\Users\USER\Desktop\work2\.env'),
        Path.cwd() / '.env',
        Path(__file__).parent.parent / '.env',
        Path(__file__).parent / '.env'
    ]
    
    env_loaded = False
    for env_path in env_paths:
        if env_path.exists():
            load_dotenv(env_path, override=True)
            print(f"✅ .env 파일 로드: {env_path}")
            env_loaded = True
            break
    
    if not env_loaded:
        print("⚠️ .env 파일을 찾을 수 없습니다")
        
except ImportError:
    print("⚠️ python-dotenv가 설치되지 않았습니다")

# API 키
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
ELEVENLABS_API_KEY = os.environ.get('ELEVENLABS_API_KEY')

print(f"📌 API 키 상태:")
print(f"   - OpenAI: {'✅ 설정됨' if OPENAI_API_KEY else '❌ 없음'}")
print(f"   - ElevenLabs: {'✅ 설정됨' if ELEVENLABS_API_KEY else '❌ 없음'}")
print("=" * 60 + "\n")

# API 클라이언트 초기화
OPENAI_CLIENT = None
ELEVENLABS_CLIENT = None

if OPENAI_API_KEY:
    try:
        from openai import OpenAI
        OPENAI_CLIENT = OpenAI(api_key=OPENAI_API_KEY)
        print("✅ OpenAI 클라이언트 초기화 완료")
    except ImportError:
        print("⚠️ OpenAI 패키지가 설치되지 않았습니다")

if ELEVENLABS_API_KEY:
    try:
        from elevenlabs import ElevenLabs, VoiceSettings
        ELEVENLABS_CLIENT = ElevenLabs(api_key=ELEVENLABS_API_KEY)
        print("✅ ElevenLabs 클라이언트 초기화 완료")
    except ImportError:
        print("⚠️ ElevenLabs 패키지가 설치되지 않았습니다")


class TTSGenerator:
    """TTS 오디오 생성기 - Scene별 다른 음성"""
    
    # Scene별 음성 매핑 (5개 고정)
    SCENE_VOICES = {
        1: {'id': 'JBFqnCBsd6RMkjVDRZzb', 'name': 'George'},
        2: {'id': 'TX3LPaxmHKxFdv7VOQHJ', 'name': 'Liam'},
        3: {'id': 'XrExE9yKIg1WjnnlVkGX', 'name': 'Matilda'},
        4: {'id': 'onwK4e9ZLuTAKqWW03F9', 'name': 'Daniel'},
        5: {'id': 'N2lVS1w4EtoT3dr4eOWO', 'name': 'Callum'}
    }
    
    # OpenAI 음성 매핑 (fallback)
    OPENAI_SCENE_VOICES = {
        1: 'echo',
        2: 'fable',
        3: 'nova',
        4: 'onyx',
        5: 'alloy'
    }
    
    # 기본 무음 구간 (초)
    SENTENCE_GAP = 0.5  # 문장 사이
    SCENE_GAP = 2.0      # 장면 사이
    
    def __init__(self, session_path, script_path, output_dir, 
                 sentence_gap=None, scene_gap=None):
        """
        초기화
        
        Args:
            session_path: 세션 경로
            script_path: 스크립트 파일 경로
            output_dir: 오디오 출력 디렉토리
            sentence_gap: 문장 간 무음 (초)
            scene_gap: 장면 간 무음 (초)
        """
        self.session_path = Path(session_path)
        self.script_path = Path(script_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 무음 구간 설정
        self.sentence_gap = sentence_gap if sentence_gap is not None else self.SENTENCE_GAP
        self.scene_gap = scene_gap if scene_gap is not None else self.SCENE_GAP
        
        # TTS 엔진 선택
        self.tts_engine = self._select_tts_engine()
        
        # 스크립트 로드
        with open(self.script_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # 잘못된 인코딩 문자 수정
            content = content.replace('â€™', "'")
            content = content.replace('â€œ', '"')
            content = content.replace('â€', '"')
            content = content.replace('Ã—', '×')
            self.script_data = json.loads(content)
        
        print(f"✅ TTSGenerator 초기화 완료")
        print(f"   TTS 엔진: {self.tts_engine}")
        print(f"   TTS 모델: eleven_turbo_v2_5 (가장 저렴)")
        print(f"   Scene별 음성: 5개 (George, Liam, Matilda, Daniel, Callum)")
        print(f"   무음 구간: 문장 {self.sentence_gap}초, 장면 {self.scene_gap}초")
        print(f"   스크립트: {script_path}")
        print(f"   출력 디렉토리: {output_dir}")
    
    def _select_tts_engine(self) -> str:
        """TTS 엔진 선택"""
        if ELEVENLABS_CLIENT:
            return 'elevenlabs'
        elif OPENAI_CLIENT:
            print(f"  ⚠️ ElevenLabs API 키 없음. OpenAI TTS 사용")
            return 'openai'
        else:
            print("  ⚠️ TTS API 키 없음. 더미 오디오 생성")
            return 'dummy'
    
    def generate_audio(self) -> Dict:
        """오디오 생성 메인 함수"""
        results = {
            'success': False,
            'files': [],
            'generated_count': 0,
            'failed_count': 0,
            'total_duration': 0,
            'merged_audio': None,
            'timing_info': {},
            'sentence_count': 0
        }
        
        print(f"\n🎤 오디오 생성 시작 (Scene별 다른 음성)...")
        
        try:
            # Step 1: 개별 오디오 파일 생성
            audio_files = []
            timing_info = {
                'sentence_gap': self.sentence_gap,
                'scene_gap': self.scene_gap,
                'scenes': {}
            }
            current_time = 0
            
            for scene_idx, scene in enumerate(self.script_data['scenes'], 1):
                scene_id = f"scene_{scene_idx:02d}"
                scene_info = {
                    'start': current_time,
                    'dialogues': []
                }
                
                # Scene별 음성 선택
                voice_info = self.SCENE_VOICES.get(scene_idx, self.SCENE_VOICES[1])
                
                print(f"\n  📍 Scene {scene_idx}: {scene.get('location', 'Unknown')}")
                print(f"     🎙️ Voice: {voice_info['name']} (ID: {voice_info['id'][:8]}...)")
                
                # narration 배열 처리
                narration_list = scene.get('narration', [])
                
                if not narration_list:
                    print(f"     ⚠️ narration이 비어있습니다")
                    continue
                
                for sent_idx, sentence in enumerate(narration_list, 1):
                    if sentence:
                        print(f"      📝 문장 {sent_idx}/{len(narration_list)}: {sentence[:50]}...")
                        
                        audio_file = self._generate_single_audio(
                            text=sentence,
                            scene_num=scene_idx,
                            sentence_num=sent_idx,
                            voice_info=voice_info
                        )
                        
                        if audio_file:
                            audio_files.append(audio_file)
                            duration = self._get_audio_duration(audio_file)
                            scene_info['dialogues'].append({
                                'text': sentence,
                                'start': current_time,
                                'duration': duration
                            })
                            current_time += duration + self.sentence_gap
                            results['generated_count'] += 1
                            results['sentence_count'] += 1
                            print(f"        ✅ 생성 완료 ({duration:.1f}초)")
                        else:
                            results['failed_count'] += 1
                            print(f"        ❌ 생성 실패")
                
                # 장면 간 무음 추가
                if scene_idx < len(self.script_data['scenes']):
                    current_time += self.scene_gap - self.sentence_gap
                
                scene_info['end'] = current_time
                timing_info['scenes'][scene_id] = scene_info
            
            # Step 2: 오디오 병합
            if audio_files:
                merged_audio = self._merge_audio_files_with_silence(audio_files)
                
                if merged_audio:
                    results['merged_audio'] = str(merged_audio)
                    results['total_duration'] = self._get_audio_duration(merged_audio)
                    results['success'] = True
                    
                    # 타이밍 정보 저장
                    timing_info['total_duration'] = results['total_duration']
                    timing_info['files'] = [
                        {
                            'file': f.name,
                            'duration': self._get_audio_duration(f)
                        }
                        for f in audio_files
                    ]
                    
                    timing_file = self.output_dir / "timing_info.json"
                    with open(timing_file, 'w', encoding='utf-8') as f:
                        json.dump(timing_info, f, indent=2, ensure_ascii=False)
                    
                    results['timing_info'] = timing_info
                    
                    print(f"\n✅ 오디오 생성 완료!")
                    print(f"   생성: {results['generated_count']}개")
                    print(f"   실패: {results['failed_count']}개")
                    print(f"   총 길이: {results['total_duration']:.1f}초")
                    print(f"   병합 파일: {merged_audio.name}")
            else:
                print(f"\n❌ 생성된 오디오 파일이 없습니다")
                
        except Exception as e:
            print(f"\n❌ 오디오 생성 오류: {e}")
            import traceback
            traceback.print_exc()
        
        return results
    
    def _generate_single_audio(self, text: str, scene_num: int, 
                              sentence_num: int, voice_info: Dict) -> Optional[Path]:
        """단일 오디오 생성"""
        
        # 파일명: scene_01_dialogue_01_s1.mp3
        output_filename = f"scene_{scene_num:02d}_dialogue_01_s{sentence_num}.mp3"
        output_path = self.output_dir / output_filename
        
        # 기존 파일 확인
        if output_path.exists():
            print(f"        ℹ️ 기존 파일 사용")
            return output_path
        
        # TTS 엔진에 따라 생성
        if self.tts_engine == 'elevenlabs':
            success = self._generate_elevenlabs(text, voice_info['id'], output_path)
        elif self.tts_engine == 'openai':
            success = self._generate_openai(text, scene_num, output_path)
        else:
            success = self._generate_dummy(output_path)
        
        return output_path if success else None
    
    def _generate_elevenlabs(self, text: str, voice_id: str, output_path: Path) -> bool:
        """ElevenLabs TTS 생성 - eleven_turbo_v2_5 모델 사용 (가장 저렴)"""
        try:
            # 음성 설정
            voice_settings = {
                'stability': 0.5,
                'similarity_boost': 0.75,
                'style': 0.5,
                'use_speaker_boost': False
            }
            
            from elevenlabs import VoiceSettings
            
            # API 호출 - eleven_turbo_v2_5 모델 사용 (가장 저렴)
            audio_generator = ELEVENLABS_CLIENT.text_to_speech.convert(
                text=text,
                voice_id=voice_id,
                model_id="eleven_turbo_v2_5",  # ✅ 가장 저렴한 모델
                voice_settings=VoiceSettings(
                    stability=voice_settings['stability'],
                    similarity_boost=voice_settings['similarity_boost'],
                    style=voice_settings.get('style', 0.5),
                    use_speaker_boost=voice_settings.get('use_speaker_boost', False),
                    speed=0.8  # ✅ VoiceSettings 안에 넣어야 함
                )
            )
            
            # 저장
            with open(output_path, 'wb') as f:
                for chunk in audio_generator:
                    if chunk:
                        f.write(chunk)
            
            return True
            
        except Exception as e:
            print(f"        ❌ ElevenLabs 오류: {e}")
            # 재시도
            try:
                print(f"        🔄 기본 설정으로 재시도...")
                from elevenlabs import VoiceSettings
                
                audio_generator = ELEVENLABS_CLIENT.text_to_speech.convert(
                    text=text,
                    voice_id=voice_id,
                    model_id="eleven_turbo_v2_5",  # ✅ 재시도도 가장 저렴한 모델
                    voice_settings=VoiceSettings(
                        stability=0.5,
                        similarity_boost=0.75,
                        speed=0.7  # ✅ VoiceSettings 안에 넣어야 함
                    )
                )
                
                with open(output_path, 'wb') as f:
                    for chunk in audio_generator:
                        if chunk:
                            f.write(chunk)
                
                return True
            except Exception as e2:
                print(f"        ❌ 재시도 실패: {e2}")
                return False
    
    def _generate_openai(self, text: str, scene_num: int, output_path: Path) -> bool:
        """OpenAI TTS 생성"""
        try:
            voice = self.OPENAI_SCENE_VOICES.get(scene_num, 'nova')
            
            response = OPENAI_CLIENT.audio.speech.create(
                model="tts-1",
                voice=voice,
                input=text
            )
            
            response.stream_to_file(str(output_path))
            return True
            
        except Exception as e:
            print(f"        ❌ OpenAI 오류: {e}")
            return False
    
    def _generate_dummy(self, output_path: Path) -> bool:
        """더미 오디오 생성"""
        try:
            cmd = [
                'ffmpeg', '-y',
                '-f', 'lavfi',
                '-i', 'anullsrc=r=44100:cl=mono',
                '-t', '2',
                '-acodec', 'mp3',
                str(output_path)
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except:
            return False
    
    def _merge_audio_files_with_silence(self, audio_files: List[Path]) -> Optional[Path]:
        """오디오 파일들을 무음 구간과 함께 병합"""
        if not audio_files:
            return None
        
        try:
            merged_file = self.output_dir / "merged_audio.mp3"
            if merged_file.exists():
                print(f"  🗑️ 기존 병합 파일 삭제")
                merged_file.unlink()
            
            # concat 파일 생성
            concat_file = self.output_dir / "concat_list.txt"
            
            print(f"  🔇 무음 구간: 문장 {self.sentence_gap}초, 장면 {self.scene_gap}초")
            
            with open(concat_file, 'w', encoding='utf-8') as f:
                prev_scene = None
                
                for i, audio_file in enumerate(audio_files):
                    # 현재 장면 번호 추출
                    current_scene = audio_file.stem.split('_')[1]  # scene_XX_...
                    
                    # Scene 1의 첫 번째 TTS 앞에만 2초 무음 추가
                    if i == 0 and current_scene == '01':
                        print(f"  🔇 Scene 1 첫 번째 TTS 앞: 2.0초 무음 추가")
                        initial_silence = self._create_silent_audio_temp(2.0)
                        f.write(f"file '{initial_silence.absolute()}'\n")
                    
                    # 장면이 바뀌었을 때
                    if prev_scene and prev_scene != current_scene:
                        gap = self.scene_gap - self.sentence_gap
                        if gap > 0:
                            print(f"  🔇 Scene {prev_scene} → Scene {current_scene}: {self.scene_gap}초 무음")
                            silence_file = self._create_silent_audio_temp(self.scene_gap)
                            f.write(f"file '{silence_file.absolute()}'\n")
                    
                    # 오디오 파일 추가
                    f.write(f"file '{audio_file.absolute()}'\n")
                    
                    # 마지막 파일이 아니고 같은 장면 내라면 문장 간 무음 추가
                    if i < len(audio_files) - 1:
                        next_scene = audio_files[i+1].stem.split('_')[1]
                        if current_scene == next_scene:
                            silence_file = self._create_silent_audio_temp(self.sentence_gap)
                            f.write(f"file '{silence_file.absolute()}'\n")
                    
                    prev_scene = current_scene
                
                # 마지막에 3초 엔딩 무음 추가
                print(f"  🔇 엔딩 무음: 3.0초 추가")
                end_silence = self._create_silent_audio_temp(3.0)
                f.write(f"file '{end_silence.absolute()}'\n")
            
            # FFmpeg로 병합
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                str(merged_file)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # 임시 파일 정리
            concat_file.unlink()
            for silence_file in self.output_dir.glob("silence_*.mp3"):
                silence_file.unlink()
            
            if merged_file.exists():
                file_size_mb = merged_file.stat().st_size / (1024 * 1024)
                print(f"  ✅ 오디오 병합 완료: {len(audio_files)}개 파일 + 무음 구간")
                print(f"  📊 파일 크기: {file_size_mb:.2f} MB")
                return merged_file
            else:
                print(f"  ❌ 병합 실패")
                return None
            
        except Exception as e:
            print(f"  ❌ 병합 오류: {e}")
            return None
    
    def _create_silent_audio_temp(self, duration: float) -> Path:
        """임시 무음 오디오 파일 생성"""
        import uuid
        silence_file = self.output_dir / f"silence_{uuid.uuid4().hex[:8]}.mp3"
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', f'anullsrc=duration={duration}:sample_rate=44100',
            '-c:a', 'mp3',
            str(silence_file)
        ]
        subprocess.run(cmd, capture_output=True)
        return silence_file
    
    def _get_audio_duration(self, audio_file: Path) -> float:
        """오디오 파일 길이 가져오기"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'error',
                '-show_entries', 'format=duration',
                '-of', 'json',
                str(audio_file)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            data = json.loads(result.stdout)
            return float(data['format']['duration'])
        except:
            return 0.0
    
    def cleanup_output_files(self):
        """출력 파일 정리 - 개별 오디오 파일 삭제 (병합본만 유지)"""
        print(f"\n🗑️ 개별 오디오 파일 정리 중...")
        
        try:
            merged_file = self.output_dir / "merged_audio.mp3"
            if not merged_file.exists():
                print(f"  ⚠️ 병합 파일이 없어 개별 파일 유지")
                return False
            
            # 개별 파일 삭제
            deleted_count = 0
            pattern = "scene_*_dialogue_*_s*.mp3"
            
            for file in self.output_dir.glob(pattern):
                try:
                    file.unlink()
                    deleted_count += 1
                except:
                    pass
            
            print(f"  ✅ {deleted_count}개 개별 파일 삭제 완료")
            return True
            
        except Exception as e:
            print(f"  ❌ 정리 실패: {e}")
            return False
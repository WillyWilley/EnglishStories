"""
비디오 생성기 - 단일 영상
원본 이미지 + 오디오
무음 구간을 고려한 정확한 타이밍 동기화
동적 scene 개수 지원
"""

import subprocess
import json
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple

class VideoCreator:
    """비디오 생성 클래스"""
    
    # 무음 구간 설정 (tts_generator.py와 동일)
    SENTENCE_GAP = 0.5  # 문장 사이 무음 (초)
    SCENE_GAP = 2.0     # 장면 사이 무음 (초)
    
    VIDEO_SETTINGS = {
        'resolution': '1920x1080',
        'fps': 30,
        'video_codec': 'libx264',
        'audio_codec': 'aac',
        'crf': 18,  # 높은 품질
        'preset': 'slow'
    }
    
    def __init__(self, session_path, images_dir, audio_dir, output_dir):
        """
        초기화
        
        Args:
            session_path: 세션 경로
            images_dir: 이미지 디렉토리
            audio_dir: 오디오 디렉토리
            output_dir: 출력 디렉토리
        """
        self.session_path = Path(session_path)
        self.images_dir = Path(images_dir)
        self.audio_dir = Path(audio_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # script.json에서 scene 개수 읽기
        self.scene_count = self._get_scene_count()
        
        self.ffmpeg_available = self._check_ffmpeg()
        
        print(f"✅ VideoCreator 초기화 완료")
        print(f"   FFmpeg: {'✅ 사용 가능' if self.ffmpeg_available else '❌ 없음'}")
        print(f"   Scene 개수: {self.scene_count}개")
        print(f"   출력: no_subtitle_video.mp4")
        print(f"   🔇 무음 구간: 문장 {self.SENTENCE_GAP}초, 장면 {self.SCENE_GAP}초")
    
    def _get_scene_count(self):
        """script.json에서 scene 개수 확인"""
        try:
            script_path = self.session_path / 'script.json'
            if script_path.exists():
                with open(script_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return len(data.get('scenes', []))
        except Exception as e:
            print(f"  ⚠️ script.json 읽기 실패: {e}")
        return 5  # 기본값
    
    def _check_ffmpeg(self):
        """FFmpeg 설치 확인"""
        try:
            subprocess.run(['ffmpeg', '-version'], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL, 
                         check=True)
            return True
        except:
            return False
    
    def create_video(self):
        """비디오 생성"""
        print(f"\n🎬 비디오 생성 시작...")
        
        result = {
            'status': 'processing',
            'video_path': None,
            'duration': 0,
            'scene_timings': []
        }
        
        if not self.ffmpeg_available:
            result['status'] = 'failed'
            result['error'] = "FFmpeg가 설치되지 않았습니다"
            return result
        
        try:
            # 출력 경로
            output_path = self.output_dir / "no_subtitle_video.mp4"
            
            # 리소스 수집
            images = self._collect_original_images_only()
            audio_path = self._get_merged_audio()
            
            if not images:
                raise Exception("원본 이미지를 찾을 수 없습니다")
            
            # 타이밍 정보 로드 또는 계산
            scene_durations, scene_timings = self._calculate_accurate_scene_durations()
            
            if scene_durations:
                result['scene_timings'] = scene_timings
                
                # 전체 오디오 길이
                total_duration = sum(scene_durations)
                
                print(f"  🎵 총 오디오 길이: {total_duration:.1f}초 ({total_duration/60:.1f}분)")
                print(f"  📊 장면별 타이밍:")
                for i, (duration, timing) in enumerate(zip(scene_durations, scene_timings), 1):
                    print(f"     Scene {i}: {timing['start']:.1f}초 ~ {timing['end']:.1f}초 (길이: {duration:.1f}초)")
            else:
                # 오디오가 없으면 균등 분할
                total_duration = 300
                scene_durations = [total_duration / len(images)] * len(images)
                print(f"  ⚠️ 오디오 없음 - 기본 5분 균등 분할")
            
            # 비디오 생성
            success = self._create_video_with_ffmpeg(
                images, audio_path, output_path, scene_durations
            )
            
            if success and output_path.exists():
                result['status'] = 'completed'
                result['video_path'] = str(output_path)
                result['duration'] = self._get_video_duration(output_path)
                
                file_size_mb = output_path.stat().st_size / (1024 * 1024)
                print(f"\n  ✅ 비디오 생성 완료!")
                print(f"     파일: {output_path.name}")
                print(f"     크기: {file_size_mb:.1f} MB")
                print(f"     길이: {result['duration']:.1f}초")
            else:
                result['status'] = 'failed'
                result['error'] = "비디오 생성 실패"
                
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            print(f"  ❌ 오류: {e}")
            import traceback
            traceback.print_exc()
        
        return result
    
    def _calculate_accurate_scene_durations(self) -> Tuple[List[float], List[Dict]]:
        """각 장면의 정확한 오디오 길이 계산 - 무음 구간 포함 (동적 scene 개수)"""
        
        # 타이밍 정보 파일 확인
        timing_file = self.audio_dir / "timing_info.json"
        
        if timing_file.exists():
            try:
                with open(timing_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                scene_durations = []
                scene_timings = []
                
                files = data.get('files', [])
                current_time = 0
                
                # 동적으로 scene 개수만큼 반복
                for scene_num in range(1, self.scene_count + 1):
                    scene_files = [f for f in files if f['file'].startswith(f'scene_{scene_num:02d}_')]
                    
                    if scene_files:
                        scene_duration = sum(f['duration'] for f in scene_files)
                        scene_duration += (len(scene_files) - 1) * self.SENTENCE_GAP
                        
                        # 마지막 scene이 아니면 scene 간 무음 추가
                        if scene_num < self.scene_count:
                            scene_duration += self.SCENE_GAP
                        # 마지막 scene이면 엔딩 무음 추가
                        elif scene_num == self.scene_count:
                            if scene_durations:
                                scene_1_to_n_total = sum(scene_durations)
                                total_audio_duration = data.get('total_duration', 0)
                                if total_audio_duration > 0:
                                    scene_duration = total_audio_duration - scene_1_to_n_total
                                else:
                                    scene_duration += 3.0
                            else:
                                scene_duration += 3.0
                    else:
                        scene_duration = 20
                    
                    scene_timings.append({
                        'scene': scene_num,
                        'start': current_time,
                        'end': current_time + scene_duration
                    })
                    scene_durations.append(scene_duration)
                    current_time += scene_duration
                
                # 🎯 첫 번째 씬 +2초, 마지막 씬 -2초 조정 (전체 시간 유지)
                if len(scene_durations) >= 2:
                    scene_durations[0] += 2.0  # 첫 번째 씬 +2초
                    scene_durations[-1] -= 2.0  # 마지막 씬 -2초
                    
                    # 타이밍 재계산
                    current_time = 0
                    for i, duration in enumerate(scene_durations):
                        scene_timings[i]['start'] = current_time
                        scene_timings[i]['end'] = current_time + duration
                        current_time += duration
                    
                    print(f"  🎯 이미지 타이밍 조정: 첫 씬 +2초, 마지막 씬 -2초")
                
                print(f"  ✅ 타이밍 정보 로드 완료: {timing_file.name}")
                return scene_durations, scene_timings
                
            except Exception as e:
                print(f"  ⚠️ 타이밍 정보 파일 읽기 실패: {e}")
        
        # 타이밍 정보가 없으면 직접 계산
        scene_durations = []
        scene_timings = []
        current_time = 0.0
        
        print(f"\n  ⏱️ 장면별 타이밍 계산 중... (총 {self.scene_count}개 scene)")
        
        # 동적으로 scene 개수만큼 반복
        for scene_num in range(1, self.scene_count + 1):
            scene_start = current_time
            scene_duration = 0
            
            # 패턴: scene_01_dialogue_01_s*.mp3
            pattern = f"scene_{scene_num:02d}_dialogue_*_s*.mp3"
            scene_files = sorted(self.audio_dir.glob(pattern))
            
            # 파일이 있는 경우
            if scene_files:
                # 각 오디오 파일의 실제 길이
                for audio_file in scene_files:
                    file_duration = self._get_audio_duration(audio_file)
                    scene_duration += file_duration
                
                # 문장 간 무음 추가 (파일 개수 - 1)
                sentence_gaps = (len(scene_files) - 1) * self.SENTENCE_GAP
                scene_duration += sentence_gaps
                
                print(f"     Scene {scene_num}: {len(scene_files)}개 문장, 실제 {scene_duration:.1f}초")
            else:
                # 오디오가 없으면 기본 20초
                scene_duration = 20.0
                print(f"     Scene {scene_num}: 오디오 없음 (기본 20초)")
            
            # 장면 간 무음 추가 (마지막 scene 제외)
            if scene_num < self.scene_count:
                scene_duration += self.SCENE_GAP
            
            scene_timings.append({
                'scene': scene_num,
                'start': scene_start,
                'end': scene_start + scene_duration
            })
            scene_durations.append(scene_duration)
            current_time += scene_duration
        
        return scene_durations, scene_timings
    
    def _collect_original_images_only(self) -> List[Path]:
        """원본 이미지만 수집 (동적 scene 개수)"""
        images = []
        
        print(f"\n  📂 원본 이미지 수집 중... (총 {self.scene_count}개 scene)")
        
        # 동적으로 scene 개수만큼 반복
        for i in range(1, self.scene_count + 1):
            found = False
            
            # 여러 형식 시도
            patterns = [
                f"scene_{i:02d}.png",
                f"scene_0{i}.png",
                f"scene_{i}.png",
                f"test_scene_{i:02d}.png"  # 테스트 이미지도 포함
            ]
            
            for pattern in patterns:
                img_path = self.images_dir / pattern
                if img_path.exists():
                    images.append(img_path)
                    print(f"    ✅ Scene {i}: {img_path.name}")
                    found = True
                    break
            
            if not found:
                print(f"    ⚠️ Scene {i}: 이미지를 찾을 수 없습니다")
        
        return images
    
    def _get_merged_audio(self) -> Optional[Path]:
        """병합된 오디오 파일 확인"""
        merged_audio = self.audio_dir / "merged_audio.mp3"
        
        if merged_audio.exists():
            duration = self._get_audio_duration(merged_audio)
            print(f"\n  🎵 병합 오디오 발견: {merged_audio.name} ({duration:.1f}초)")
            return merged_audio
        
        print(f"\n  ⚠️ 병합 오디오 없음 - 개별 파일 병합 시도")
        
        # 개별 파일 있으면 병합 시도
        audio_files = sorted(self.audio_dir.glob("scene_*_dialogue_*_s*.mp3"), 
                           key=self._get_sentence_sort_key)
        
        if audio_files:
            try:
                print(f"  🔄 {len(audio_files)}개 오디오 파일 병합 중...")
                
                # 무음 파일 생성
                short_silence = self.audio_dir / "silence_sentence.mp3"
                long_silence = self.audio_dir / "silence_scene.mp3"
                
                self._create_silent_audio(short_silence, self.SENTENCE_GAP)
                self._create_silent_audio(long_silence, self.SCENE_GAP)
                
                # concat 파일 생성
                concat_file = self.audio_dir / "audio_concat_list.txt"
                
                with open(concat_file, 'w', encoding='utf-8') as f:
                    sorted_files = sorted(audio_files, key=self._get_sentence_sort_key)
                    
                    for i, audio_file in enumerate(sorted_files):
                        file_path = str(audio_file.resolve()).replace('\\', '/')
                        f.write(f"file 'file:{file_path}'\n")
                        
                        if i < len(sorted_files) - 1:
                            current_scene = self._extract_scene_number(audio_file)
                            next_scene = self._extract_scene_number(sorted_files[i + 1])
                            
                            if current_scene != next_scene:
                                silence_path = str(long_silence.resolve()).replace('\\', '/')
                                f.write(f"file 'file:{silence_path}'\n")
                                print(f"    🔇 Scene {current_scene} → Scene {next_scene}: {self.SCENE_GAP}초 무음")
                            else:
                                silence_path = str(short_silence.resolve()).replace('\\', '/')
                                f.write(f"file 'file:{silence_path}'\n")
                
                cmd = [
                    'ffmpeg', '-y',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', str(concat_file),
                    '-acodec', 'copy',
                    str(merged_audio)
                ]
                
                result = subprocess.run(cmd, capture_output=True, check=True)
                
                concat_file.unlink()
                if short_silence.exists():
                    short_silence.unlink()
                if long_silence.exists():
                    long_silence.unlink()
                
                if merged_audio.exists():
                    duration = self._get_audio_duration(merged_audio)
                    print(f"  ✅ 오디오 병합 완료: {len(sorted_files)}개 파일 + 무음")
                    print(f"     총 길이: {duration:.1f}초")
                    return merged_audio
                    
            except Exception as e:
                print(f"  ❌ 병합 실패: {e}")
                
        return None
    
    def _get_sentence_sort_key(self, file_path: Path):
        """문장 파일 정렬을 위한 키 생성"""
        filename = file_path.stem
        
        # 패턴: scene_01_dialogue_01_s1
        match = re.match(r'scene_(\d+)_dialogue_(\d+)_s(\d+)', filename)
        if match:
            scene_num = int(match.group(1))
            dialogue_num = int(match.group(2))
            sentence_num = int(match.group(3))
            
            return (scene_num, dialogue_num, sentence_num)
        
        return (999, 999, 999)
    
    def _extract_scene_number(self, file_path: Path) -> int:
        """파일명에서 장면 번호 추출"""
        match = re.match(r'scene_(\d+)_', file_path.stem)
        return int(match.group(1)) if match else 0
    
    def _create_silent_audio(self, output_path: Path, duration: float):
        """무음 오디오 파일 생성"""
        if output_path.exists():
            return
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', f'anullsrc=duration={duration}:sample_rate=44100',
            '-acodec', 'mp3',
            str(output_path)
        ]
        
        subprocess.run(cmd, capture_output=True)
    
    def _create_video_with_ffmpeg(self, images: List[Path], audio_path: Optional[Path], 
                                   output_path: Path, scene_durations: List[float]) -> bool:
        """FFmpeg로 비디오 생성 (동적 scene 개수)"""
        
        # concat 파일 생성
        concat_file = self.output_dir / "video_concat_list.txt"
        
        # 임시 비디오 파일들 생성
        temp_videos = []
        
        try:
            print(f"\n  🎨 원본 이미지로 비디오 생성 중... (총 {self.scene_count}개 scene)")
            print(f"  🔇 무음 구간이 고려된 타이밍 적용")
            
            # 동적으로 scene 개수만큼 처리
            for i, (img_path, duration) in enumerate(zip(images[:self.scene_count], scene_durations[:self.scene_count])):
                temp_video = self.output_dir / f"temp_scene_{i+1}.mp4"
                temp_videos.append(temp_video)
                
                # 각 장면별 비디오 생성
                cmd = [
                    'ffmpeg', '-y',
                    '-loop', '1',
                    '-framerate', '30',
                    '-i', str(img_path),
                    '-t', str(duration),
                    '-c:v', 'libx264',
                    '-preset', self.VIDEO_SETTINGS['preset'],
                    '-crf', str(self.VIDEO_SETTINGS['crf']),
                    '-pix_fmt', 'yuv420p',
                    '-vf', f'scale={self.VIDEO_SETTINGS["resolution"]}',
                    str(temp_video)
                ]
                
                subprocess.run(cmd, capture_output=True, check=True)
                print(f"    ✅ Scene {i+1} 비디오 생성: {duration:.1f}초")
            
            # concat 파일 작성
            with open(concat_file, 'w', encoding='utf-8') as f:
                for video in temp_videos:
                    file_path = str(video.resolve()).replace('\\', '/')
                    f.write(f"file 'file:{file_path}'\n")
            
            # 비디오 병합
            if audio_path and audio_path.exists():
                # 오디오와 함께 병합
                cmd = [
                    'ffmpeg', '-y',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', str(concat_file),
                    '-i', str(audio_path),
                    '-c:v', 'copy',
                    '-c:a', self.VIDEO_SETTINGS['audio_codec'],
                    '-shortest',
                    str(output_path)
                ]
            else:
                # 오디오 없이 비디오만
                cmd = [
                    'ffmpeg', '-y',
                    '-f', 'concat',
                    '-safe', '0',
                    '-i', str(concat_file),
                    '-c:v', 'copy',
                    str(output_path)
                ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if output_path.exists():
                # 임시 파일 정리
                for temp_video in temp_videos:
                    if temp_video.exists():
                        temp_video.unlink()
                if concat_file.exists():
                    concat_file.unlink()
                
                return True
            else:
                print(f"  ❌ 비디오 생성 실패")
                if result.stderr:
                    print(f"  FFmpeg 에러: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"  ❌ FFmpeg 오류: {e}")
            # 임시 파일 정리
            for temp_video in temp_videos:
                if temp_video.exists():
                    temp_video.unlink()
            if concat_file.exists():
                concat_file.unlink()
            return False
    
    def _get_audio_duration(self, audio_path: Path) -> float:
        """오디오 파일 길이 확인"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                str(audio_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            return float(data.get('format', {}).get('duration', 0))
        except:
            return 0
    
    def _get_video_duration(self, video_path: Path) -> float:
        """비디오 길이 확인"""
        try:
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
            return 0


if __name__ == "__main__":
    print("Video Creator 모듈 테스트")
    print(f"무음 구간: 문장 {VideoCreator.SENTENCE_GAP}초, 장면 {VideoCreator.SCENE_GAP}초")
    print("오디오와 이미지의 정확한 동기화를 지원합니다.")
    print("동적 scene 개수 지원")
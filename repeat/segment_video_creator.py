#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
세그먼트 비디오 생성기 - 각 문장별로 개별 영상 클립 생성 (영어 전용)
"""

import os
import json
import subprocess
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageEnhance


class SegmentVideoCreator:
    """세그먼트 비디오 생성기 - 영어 전용"""
    
    def __init__(self, session_path: str):
        """
        Args:
            session_path: 세션 폴더 경로 (예: data/test)
        """
        self.session_path = Path(session_path)
        
        # 경로 설정
        self.script_file = self.session_path / "script.json"
        self.audio_dir = self.session_path / "audio"
        self.images_dir = self.session_path / "images"
        self.segments_dir = self.session_path / "video" / "segments"
        self.output_dir = self.session_path / "video"
        
        # 폰트 경로 (상위 폴더의 assets/fonts)
        self.fonts_dir = Path(__file__).parent.parent / "assets" / "fonts"
        
        # 출력 디렉토리 생성
        self.segments_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 영상 설정
        self.video_settings = {
            'width': 1920,
            'height': 1080,
            'fps': 30,
            'video_codec': 'libx264',
            'audio_codec': 'aac',
            'crf': 18,
            'preset': 'medium'
        }
        
        # 자막 스타일 설정 (영어 전용)
        self.subtitle_style = {
            "font": "Inter_18pt-Regular.ttf",
            "fontsize": 80,
            "color": "white",
            "y_position": 500,  # 중앙 하단
            "line_height": 100,
            "char_limit": 40,   # 줄당 40자 (단어 단위)
        }
        
        # FFmpeg 확인
        self._check_ffmpeg()
        
        print(f"영어 영상 생성기 초기화")
        print(f"   세션: {self.session_path.name}")
        print(f"   스크립트: {self.script_file}")
        print(f"   오디오: {self.audio_dir}")
        print(f"   이미지: {self.images_dir}")
        print(f"   세그먼트 출력: {self.segments_dir}")
    
    def _check_ffmpeg(self):
        """FFmpeg 설치 확인"""
        try:
            subprocess.run(['ffmpeg', '-version'], 
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL, 
                         check=True)
            print("   FFmpeg: 사용 가능")
        except:
            raise RuntimeError("FFmpeg가 설치되지 않았습니다")
    
    def load_script(self) -> Optional[Dict]:
        """스크립트 로드"""
        if not self.script_file.exists():
            print(f"스크립트 파일이 없습니다: {self.script_file}")
            return None
        
        try:
            with open(self.script_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            print(f"\n스크립트 로드 완료")
            print(f"   제목: {data.get('title', 'Unknown')}")
            print(f"   장면 수: {len(data.get('scenes', []))}개")
            
            # 전체 세그먼트 수 계산 (문장 단위)
            total_segments = 0
            for scene in data.get('scenes', []):
                total_segments += len(scene.get('narration', []))
            
            print(f"   전체 세그먼트 수: {total_segments}개")
            return data
            
        except Exception as e:
            print(f"스크립트 로드 실패: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def create_dark_image(self, original_image_path: Path, output_path: Path, darkness: float = 0.3) -> bool:
        """원본 이미지를 70% 어둡게 만들고 1920x1080으로 리사이즈하여 저장
        
        Args:
            original_image_path: 원본 이미지 경로
            output_path: 출력 이미지 경로
            darkness: 밝기 비율 (0.3 = 70% 어둡게)
        
        Returns:
            성공 여부
        """
        try:
            # 이미지 열기
            img = Image.open(original_image_path)
            
            # RGB로 변환
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # 1920x1080으로 리사이즈
            img = img.resize((1920, 1080), Image.Resampling.LANCZOS)
            
            # 밝기 조절 (ImageEnhance.Brightness 사용)
            enhancer = ImageEnhance.Brightness(img)
            dark_img = enhancer.enhance(darkness)  # 0.3 = 70% 어둡게
            
            # 저장
            dark_img.save(output_path, 'PNG')
            return True
            
        except Exception as e:
            print(f"      어두운 이미지 생성 실패: {e}")
            return False
    
    def get_audio_duration(self, audio_path: Path) -> float:
        """FFprobe로 오디오 길이 가져오기"""
        try:
            cmd = [
                'ffprobe',
                '-v', 'error',
                '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1',
                str(audio_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            duration = float(result.stdout.strip())
            return duration
            
        except Exception as e:
            print(f"오디오 길이 측정 실패 {audio_path.name}: {e}")
            return 3.0  # 기본값
    
    def _split_text_for_subtitle(self, text: str) -> List[str]:
        """자막용 텍스트를 여러 줄로 분할 (줄 수 제한 없음)"""
        if not text or not text.strip():
            return [""]
        
        char_limit = self.subtitle_style['char_limit']  # 40자
        words = text.split()
        lines = []
        current_line = ""
        
        # 문장 부호만 있는 단어 체크하는 함수
        def is_only_punctuation(word):
            return len(word) <= 2 and all(c in '.,!?;:。、，！？' for c in word)
        
        i = 0
        while i < len(words):
            word = words[i]
            
            # 다음 단어가 문장 부호만 있는 경우, 현재 단어와 합치기
            if i + 1 < len(words) and is_only_punctuation(words[i + 1]):
                word = f"{word}{words[i + 1]}"
                i += 1
            
            # 현재 줄에 단어 추가 시도
            if current_line:
                test_line = f"{current_line} {word}"
            else:
                test_line = word
            
            if len(test_line) <= char_limit:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                    current_line = word
                else:
                    lines.append(word)
                    current_line = ""
            
            i += 1
        
        # 마지막 줄 추가
        if current_line:
            lines.append(current_line)
        
        # 빈 줄 제거
        lines = [line.strip() for line in lines if line.strip()]
        
        return lines if lines else [""]
    
    def _create_subtitle_image(self, 
                               base_image_path: Path,
                               english_text: str,
                               output_path: Path) -> bool:
        """영어 자막만 포함된 이미지 생성 (줄 수 제한 없음)"""
        try:
            # 베이스 이미지 로드
            img = Image.open(base_image_path).convert('RGB')
            
            # 반투명 레이어 생성
            overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
            overlay_draw = ImageDraw.Draw(overlay)
            
            width, height = img.size
            
            # 박스 설정
            box_padding = 10
            box_color = (0, 0, 0, 128)
            
            # 폰트 로드
            try:
                font = ImageFont.truetype(
                    str(self.fonts_dir / self.subtitle_style['font']),
                    self.subtitle_style['fontsize']
                )
            except Exception as e:
                print(f"      폰트 로드 실패, 기본 폰트 사용: {e}")
                font = ImageFont.load_default()
            
            # 텍스트 줄바꿈
            lines = self._split_text_for_subtitle(english_text)
            
            # 시작 Y 위치 계산 (줄 수에 따라 자동 조정)
            total_height = len(lines) * self.subtitle_style['line_height']
            start_y = self.subtitle_style['y_position'] - (total_height // 2)
            
            # 박스 그리기
            y_pos = start_y
            boxes_info = []
            
            for line in lines:
                bbox = font.getbbox(line)
                text_width = bbox[2] - bbox[0]
                x_pos = (width - text_width) // 2
                
                # 박스
                box_x1 = x_pos - box_padding
                box_y1 = y_pos + bbox[1] - box_padding
                box_x2 = x_pos + text_width + box_padding
                box_y2 = y_pos + bbox[3] + box_padding
                
                overlay_draw.rectangle([box_x1, box_y1, box_x2, box_y2], fill=box_color)
                
                boxes_info.append((x_pos, y_pos, line))
                y_pos += self.subtitle_style['line_height']
            
            # 반투명 레이어 합성
            img = img.convert('RGBA')
            img = Image.alpha_composite(img, overlay)
            img = img.convert('RGB')
            
            # 텍스트 그리기
            draw = ImageDraw.Draw(img)
            
            for x_pos, y_pos, line in boxes_info:
                # 외곽선 (검은색)
                for dx in [-3, 0, 3]:
                    for dy in [-3, 0, 3]:
                        if dx != 0 or dy != 0:
                            draw.text((x_pos + dx, y_pos + dy), line, 
                                    font=font, fill='black')
                
                # 메인 텍스트 (흰색)
                draw.text((x_pos, y_pos), line, 
                         font=font, fill=self.subtitle_style['color'])
            
            # 이미지 저장
            img.save(output_path, 'PNG')
            return True
            
        except Exception as e:
            print(f"자막 이미지 생성 실패: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def create_segment(self,
                      segment_id: str,
                      sentence: str,
                      audio_path: Path,
                      image_path: Path) -> Optional[Path]:
        """단일 세그먼트 비디오 생성
        
        Args:
            segment_id: 세그먼트 ID (예: scene_01_dialogue_01_s1)
            sentence: 영어 문장
            audio_path: 오디오 파일 경로
            image_path: 이미지 파일 경로
        """
        print(f"\n   세그먼트 생성: {segment_id}")
        print(f"      문장: {sentence[:60]}...")
        
        # 오디오 파일 확인
        if not audio_path.exists():
            print(f"      ❌ 오디오 없음: {audio_path.name}")
            return None
        
        # 이미지 파일 확인
        if not image_path.exists():
            print(f"      ❌ 이미지 없음: {image_path.name}")
            return None
        
        # 오디오 길이 측정
        audio_duration = self.get_audio_duration(audio_path)
        print(f"      오디오 길이: {audio_duration:.2f}초")
        
        # 자막 이미지 생성
        subtitle_image_path = self.segments_dir / f"{segment_id}_subtitle.png"
        success = self._create_subtitle_image(
            image_path,
            sentence,
            subtitle_image_path
        )
        
        if not success:
            print(f"      ❌ 자막 이미지 생성 실패")
            return None
        
        # 출력 경로
        output_path = self.segments_dir / f"{segment_id}.mp4"
        
        # 총 길이 (오디오 2회 반복 + 2초 무음 2회)
        silence_duration = 2.0
        total_duration = (audio_duration + silence_duration) * 2
        
        try:
            # FFmpeg로 비디오 생성 (오디오 2회 반복)
            # 타임라인: [오디오] → [2초 무음] → [오디오] → [2초 무음]
            cmd = [
                'ffmpeg', '-y',
                '-loop', '1',
                '-i', str(subtitle_image_path),
                '-i', str(audio_path),
                '-filter_complex',
                # 오디오를 2개로 복사
                f'[1:a]asplit=2[a1][a2];'
                # 첫 번째: 오디오 + 2초 무음
                f'[a1]apad=pad_dur={silence_duration}[a1_padded];'
                # 두 번째: 오디오 + 2초 무음
                f'[a2]apad=pad_dur={silence_duration}[a2_padded];'
                # 두 개를 연결
                f'[a1_padded][a2_padded]concat=n=2:v=0:a=1[a]',
                '-map', '0:v',
                '-map', '[a]',
                '-t', str(total_duration),
                '-c:v', self.video_settings['video_codec'],
                '-preset', self.video_settings['preset'],
                '-crf', str(self.video_settings['crf']),
                '-c:a', self.video_settings['audio_codec'],
                '-r', str(self.video_settings['fps']),
                '-pix_fmt', 'yuv420p',
                str(output_path)
            ]
            
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True
            )
            
            print(f"      ✅ 세그먼트 생성 완료: {output_path.name}")
            
            # 임시 자막 이미지 삭제
            subtitle_image_path.unlink()
            
            return output_path
            
        except subprocess.CalledProcessError as e:
            print(f"      ❌ FFmpeg 오류:")
            print(f"         {e.stderr[:200]}")
            return None
        except Exception as e:
            print(f"      ❌ 비디오 생성 실패: {e}")
            return None
    
    def create_all_segments(self, force_recreate: bool = False) -> List[Path]:
        """모든 세그먼트 생성"""
        print(f"\n{'='*60}")
        print(f"세그먼트 비디오 생성")
        print(f"{'='*60}")
        
        # 스크립트 로드
        script_data = self.load_script()
        if not script_data:
            return []
        
        segment_paths = []
        total_segments = 0
        created_segments = 0
        skipped_segments = 0
        failed_segments = 0
        
        # 전체 세그먼트 수 계산
        for scene in script_data.get('scenes', []):
            total_segments += len(scene.get('narration', []))
        
        print(f"\n생성할 세그먼트: {total_segments}개")
        
        current_segment = 0
        
        for scene in script_data.get('scenes', []):
            scene_num = scene['scene_number']
            scene_num_str = f"{scene_num:02d}"
            
            # Scene 이미지 경로
            original_image = self.images_dir / f"scene_{scene_num_str}.png"
            dark_image = self.images_dir / f"scene_{scene_num_str}_dark.png"
            
            # dark 이미지가 없으면 자동 생성
            if not dark_image.exists() and original_image.exists():
                print(f"   🎨 dark 이미지 생성 중: scene_{scene_num_str}_dark.png")
                if not self.create_dark_image(original_image, dark_image):
                    print(f"   ⚠️  dark 이미지 생성 실패 - 원본 이미지 사용")
                    dark_image = original_image
            elif not dark_image.exists():
                print(f"   ⚠️  원본 이미지 없음: {original_image.name}")
                dark_image = original_image
            
            image_path = dark_image
            
            # narration 문장들 처리
            narrations = scene.get('narration', [])
            
            for sent_idx, sentence in enumerate(narrations, 1):
                current_segment += 1
                # dialogue_01을 narration으로 변경하거나, 간단히 숫자만 사용
                segment_id = f"scene_{scene_num_str}_dialogue_01_s{sent_idx}"
                output_path = self.segments_dir / f"{segment_id}.mp4"
                
                print(f"\n[{current_segment}/{total_segments}] {segment_id}")
                
                # 기존 파일 확인
                if not force_recreate and output_path.exists():
                    print(f"   ⏭️  이미 존재함 - 건너뜀")
                    segment_paths.append(output_path)
                    skipped_segments += 1
                else:
                    audio_path = self.audio_dir / f"{segment_id}.mp3"
                    
                    result = self.create_segment(
                        segment_id,
                        sentence,
                        audio_path,
                        image_path
                    )
                    
                    if result:
                        segment_paths.append(result)
                        created_segments += 1
                    else:
                        failed_segments += 1
        
        # 결과 요약
        print(f"\n{'='*60}")
        print(f"세그먼트 생성 완료")
        print(f"{'='*60}")
        print(f"   전체: {total_segments}개")
        print(f"   생성: {created_segments}개")
        print(f"   건너뜀: {skipped_segments}개")
        print(f"   실패: {failed_segments}개")
        print(f"   성공: {len(segment_paths)}개")
        
        return segment_paths
    
    def cleanup_segments(self):
        """세그먼트 비디오 파일들 정리 (병합 후 삭제)"""
        print(f"\n세그먼트 파일 정리 중...")
        
        cleaned_count = 0
        
        if self.segments_dir.exists():
            # 모든 세그먼트 비디오 삭제
            for segment_file in self.segments_dir.glob("scene_*.mp4"):
                try:
                    segment_file.unlink()
                    cleaned_count += 1
                except Exception as e:
                    print(f"   경고: {segment_file.name} 삭제 실패 - {e}")
            
            # 임시 자막 이미지 삭제
            for temp_file in self.segments_dir.glob("*_subtitle.png"):
                try:
                    temp_file.unlink()
                    cleaned_count += 1
                except:
                    pass
            
            # concat 리스트 파일 삭제
            concat_file = self.output_dir / "concat_list.txt"
            if concat_file.exists():
                try:
                    concat_file.unlink()
                    cleaned_count += 1
                except:
                    pass
        
        if cleaned_count > 0:
            print(f"   정리 완료: {cleaned_count}개 파일 삭제")
        else:
            print(f"   정리할 파일 없음")


def main():
    """메인 실행 함수"""
    import sys
    
    if len(sys.argv) < 2:
        print("사용법: python segment_video_creator.py <session_path>")
        print("예시: python segment_video_creator.py data/test")
        return
    
    session_path = sys.argv[1]
    
    try:
        creator = SegmentVideoCreator(session_path)
        segment_paths = creator.create_all_segments()
        
        if segment_paths:
            print(f"\n✅ 세그먼트 생성 완료! ({len(segment_paths)}개)")
            sys.exit(0)
        else:
            print(f"\n❌ 세그먼트 생성 실패!")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
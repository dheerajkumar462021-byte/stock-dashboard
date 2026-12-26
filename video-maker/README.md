# Video maker: script in, YouTube video out

## One-time setup
1. Install Python 3 from python.org.
2. Install ffmpeg:
   - Windows: download from ffmpeg.org (builds page) and add its `bin` folder to PATH.
   - Mac: `brew install ffmpeg`
   - Linux: `sudo apt install ffmpeg`
3. Install the Python packages: `pip install gtts pillow`

## Make a video
1. Copy `script_example.txt` and edit it, or write your own script.
2. Run: `python make_video.py my_script.txt`
3. Open the `output` folder:
   - `video.mp4`: 1920x1080 video, ready to upload
   - `thumbnail.png`: thumbnail image
   - `upload.txt`: title, description and tags to paste into YouTube

## Script format
- Put `title:`, `description:` and `tags:` at the top.
- Each scene is a block separated by a blank line:
  - `big:` large text on screen. Use `|` to start a new line.
  - `small:` a smaller caption under it.
  - `say:` the narration.
  - `voice:` (optional) path to your own recording, for example `voice: my_recording.mp3`. If you give one, it is used instead of the robot voice.
- Lines starting with `#` are comments.

## Using your own voice
Record each narration as an MP3 or WAV file, then add `voice: file.mp3` to that scene. Your own voice usually sounds far more natural than the default voice.

## YouTube rules to keep in mind
- Make each video your own: your own script, facts and opinion. Mass-produced or templated videos are not eligible for monetisation.
- Don't use copyrighted clips, music or broadcast footage you don't have rights to.
- If you use realistic AI-generated scenes or voices, YouTube asks you to label them as altered or synthetic.
- Check every fact against a reliable source before publishing.

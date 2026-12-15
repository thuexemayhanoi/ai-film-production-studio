"""Offline YouTube production handoff. No network or credential handling."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ID = re.compile(r'UC[A-Za-z0-9_-]{22}')
VIDEO = re.compile(r'[A-Za-z0-9_-]{11}')
HEAD = ('Channel ID|Video ID|Chủ đề|Tiêu đề|Ngôn ngữ|Keyword|Search intent|Phong cách|'
        'Thời lượng (giây)|Kịch bản|Render|Thumbnail|SEO|QA|Lịch đăng UTC|URL|Views|'
        'CTR|Retention|Watch time (phút)|Subscribers net|Checkpoint').split('|')

def require(ok, why):
    if not ok:
        raise ValueError(why)

def digest(file):

    with file.open('rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def rate(metrics, key):
    x = metrics.get(key)
    require(x is None or (type(x) in (int, float) and 0 <= x <= 1), key)
    return x

def analyze(metrics):
    ctr, retention = rate(metrics,'ctr'), rate(metrics,'retention')
    if metrics.get('impressions',0) < 500:
        return 'Chưa đủ mẫu impressions để so CTR'
    if ctr is None or retention is None:
        return 'Thiếu CTR hoặc retention đo được'
    return 'Xem lại title/thumbnail' if ctr < .03 else ('Xem lại 30 giây đầu' if retention < .30 else 'So tiếp với video cùng định dạng')

def ypp(y):
    uploads = y['public_uploads_90d']
    subs, hours, shorts = [y[k] for k in ('subs','public_hours_12m','qualified_shorts_90d')]
    return {'early_numeric_only': subs >= 500 and uploads >= 3 and (hours >= 3000 or shorts >= 3000000),
            'ads_numeric_only': subs >= 1000 and (hours >= 4000 or shorts >= 10000000),
            'studio_confirmation_required': True}

def make_matrix(out, rows=(), channels=()):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    for name, cols, values in [('Videos',HEAD,rows),('Channels',['Channel ID','Language','Niche','Style','OAuth profile alias','Matrix path'],channels)]:
        sheet = book.active if name == 'Videos' else book.create_sheet()
        sheet.title = name
        sheet.append(cols)
        for row in values:
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value,str):
                    cell.data_type = 's'
        sheet.freeze_panes = 'C2' if name == 'Videos' else 'A2'
        sheet.auto_filter.ref = sheet.dimensions
        for c in sheet[1]:
            c.font = Font(bold=True,color='FFFFFF')
            c.fill = PatternFill('solid',fgColor='204666')
            sheet.column_dimensions[get_column_letter(c.column)].width = max(18,min(45,len(c.value)+8))
        if name == 'Videos':
            for row in sheet.iter_rows(min_row=2,max_row=sheet.max_row,min_col=18,max_col=19):
                for c in row: c.number_format = '0.0%'
    book.save(out)

def probe(path):
    args = ['ffprobe','-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,image2,png_pipe,jpeg_pipe','-show_format','-show_streams','-of','json',str(path)]
    return json.loads(subprocess.check_output(args, timeout=30))

def validate_srt(path, dur):
    lines = path.read_text(encoding='utf-8-sig').strip().splitlines()
    prior = 0
    stamps = [s for s in lines if ' --> ' in s]
    require(bool(stamps), 'SRT empty')
    def seconds(s):
        h,m,sec,ms = map(int,re.split('[:,]',s))
        require(m < 60 and sec < 60,'SRT timestamp')
        return h*3600+m*60+sec+ms/1000
    for s in stamps:
        a,b = map(seconds,s.split(' --> '))
        require(prior <= a < b <= dur + .05,'SRT timing')
        prior = b

def local_asset(root, name):
    p = (root/name).resolve()
    require(p.is_relative_to(root) and p.is_file(), 'Missing asset or outside job')
    return p

def pipeline(cfg, job, root, out):
    channel = cfg['channel_id']
    require(ID.fullmatch(channel) and job['channel_id'] == channel,'Wrong channel')
    require(job['language'] == cfg['language'], 'Wrong language')
    require(bool(job.get('rights_reviewed')) and job['rights_reviewed'] is True, 'Rights hold')
    require(type(job.get('made_for_kids')) is bool and type(job.get('synthetic_disclosure')) is bool, 'Missing disclosure')
    require(0 < len(job['title']) <= 100 and len(job['description'].encode()) <= 5000, 'Metadata limits')
    require(all(k.strip() for k in [job['hook'],job['keyword'],job['topic'],job['intent']]), 'Brief incomplete')
    require(len(job['hashtags']) <= 5 and all(re.fullmatch(r'#\w+', x) for x in job['hashtags']), 'Hashtags')
    hook_review = {'method':'editorial-only','score':None}
    if job['language'].lower().split('-')[0]=='en':
        from vendor.utillayer.hookscore import score
        parts, verdict, _, _ = score(job['hook'])
        hook_review = {'method':'English heuristic, not a retention prediction','score':verdict,'parts':parts}
    cache_key = hashlib.sha256(json.dumps([job['keyword'],cfg['language'],cfg['niche']],ensure_ascii=False).encode()).hexdigest()
    source = job['research']
    require(all(x.get('source') and x.get('observed_on') for x in source),'Research evidence')
    require(bool(source),'Research evidence')
    ranked = sorted(source, key=lambda x: x['fit'], reverse=True)
    cut = job.get('cut')
    if cut:
        require(job['format']=='short' and VIDEO.fullmatch(cut['parent_video_id'])
                and cut['parent_channel_id']==channel and 0 <= cut['start'] < cut['end']
                and 45 <= cut['end']-cut['start'] <= 55, 'Short cut not eligible')
    media = local_asset(root,job['video'])
    thumb = local_asset(root,job['thumbnail'])
    srt = local_asset(root,job['captions'])
    info = probe(media)
    streams = info['streams']
    v = next((s for s in streams if s['codec_type']=='video'),{})
    require(v and any(s['codec_type']=='audio' for s in streams),'Video/audio required')
    require(info['format']['format_name'].split(',').count('mp4') and v['codec_name']=='h264','MP4 / H264 required')
    dur = float(info['format']['duration'])
    if job['format']=='short':
        require(45 <= dur <= 55 and v['height'] > v['width'],'Short duration/orientation')
    tv = probe(thumb)['streams'][0]
    require(tv['codec_name'] in ('mjpeg','png') and tv['width'] >= 640 and thumb.stat().st_size <= 2*1024**2,'Thumbnail')
    validate_srt(srt,dur)
    dt = datetime.fromisoformat(job['schedule'])
    require(dt.tzinfo is not None and dt > datetime.now(timezone.utc),'Future zoned timestamp required')
    if job.get('playlist'):
        require(job['playlist'] in cfg.get('playlist_allowlist',[]),'Playlist not allowed')
    metrics = job['metrics']
    growth = analyze(metrics)
    hashes = {p.name:digest(p) for p in (media,thumb,srt)}
    receipt = {'mode':'DRY_RUN','channel_id':channel,'video_id':None,'network_calls':0,
               'research':ranked,'research_cache_key':cache_key,'script_hook':job['hook'],'hook_review':hook_review,'short_cut':cut,
               'qa':{'technical':'PASS','editorial':'REVIEW_REQUIRED','duration':dur,'asset_sha256':hashes},
               'draft':{'title':job['title'],'description':job['description'],'hashtags':job['hashtags'],
                        'initial_visibility':'private','scheduled_utc':dt.astimezone(timezone.utc).isoformat(),
                        'playlist':job.get('playlist'),'made_for_kids':job['made_for_kids'],
                        'synthetic_disclosure':job['synthetic_disclosure']},
               'analytics_fixture':metrics,'growth_heuristic':growth,'ypp':ypp(job['ypp'])}
    out.mkdir(parents=True,exist_ok=False)
    (out/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    make_matrix(out/'YOUTUBE-GROWTH-MASTER-MATRIX.xlsx',[[channel,None,job['topic'],job['title'],job['language'],job['keyword'],job['intent'],cfg['style'],dur,'FIXTURE','PASS','PASS kỹ thuật','DRAFT','PASS kỹ thuật',dt.astimezone(timezone.utc).isoformat(),None,metrics.get('views'),metrics.get('ctr'),metrics.get('retention'),metrics.get('watch_minutes'),metrics.get('subscribers_net'),'DRY_RUN']],[[channel,cfg['language'],cfg['niche'],cfg['style'],cfg['oauth_alias'],cfg['matrix']]])
    return receipt

def make_short(source, output, start, duration):
    require(source.is_file() and source.suffix.lower()=='.mp4', 'Local MP4 required')
    require(0 <= start and 45 <= duration <= 55, 'Clip must be 45–55s')
    require(not output.exists() and output.suffix.lower()=='.mp4', 'New MP4 required')
    require(start+duration <= float(probe(source)['format']['duration']), 'End exceeds source')
    subprocess.run(['ffmpeg','-n','-v','error','-nostdin','-ss',str(start),
                    '-protocol_whitelist','file','-f','mov','-i',str(source.resolve()),
                    '-t',str(duration),'-map','0:v:0','-map','0:a:0',
                    '-vf','scale=720:1280:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1',
                    '-c:v','libx264','-threads','2','-preset','veryfast','-pix_fmt','yuv420p',
                    '-c:a','aac','-movflags','+faststart',str(output.resolve())],timeout=300,check=True)

def main():
    p=argparse.ArgumentParser()
    mode=p.add_subparsers(dest='cmd',required=True)
    m=mode.add_parser('matrix'); m.add_argument('output',type=Path)
    d=mode.add_parser('dry-run'); d.add_argument('--channel',type=Path,required=True); d.add_argument('--job',type=Path,required=True); d.add_argument('--output',type=Path,required=True)
    c=mode.add_parser('cut-short')
    c.add_argument('source',type=Path); c.add_argument('output',type=Path)
    c.add_argument('--start',type=float,required=True); c.add_argument('--duration',type=float,required=True)
    a=p.parse_args()
    if a.cmd=='matrix':
        require(not a.output.exists(),'Will not overwrite workbook')
        make_matrix(a.output)
    elif a.cmd=='cut-short':
        make_short(a.source,a.output,a.start,a.duration)
    else:
        print(json.dumps(pipeline(load(a.channel),load(a.job),a.job.resolve().parent,a.output),ensure_ascii=False))

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e:
        sys.exit(f'BLOCKED: {e}')

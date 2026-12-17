import json
import os
import subprocess
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent
cli = os.getenv('PHOTOCRAFT_CLI', r'D:\artcraft\photocraft\PhotoCraft\photocraft-cli.exe')
names = ['Halftone','Risograph','Newsprint','Photocopy','Ink','Torn','Wear','Bleed']
catalog = json.loads((folder/'catalog.json').read_text(encoding='utf8'))


def make(source, recipe):
    config = json.loads(recipe.read_text(encoding='utf-8-sig'))
    if source.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or config['mode'] not in range(5):
        raise ValueError('请选择 PNG / JPG / WebP 和 PaperLab 配方')
    dest = source.with_suffix('.PaperLab.pcraft')
    if dest.exists():
        raise FileExistsError(f'已有同名工程，请先改名：{dest}')
    args = [cli, 'run', str(source)]

    def command(action, **options):
        args.extend(['--cmd',action,'--params',json.dumps(options)])

    if len(config['enabled']) == 3:
        config['enabled'].insert(1, False)
    for enabled, index in zip(config['enabled'],[config['mode'],7,6,5],strict=True):
        if not enabled:
            continue
        name = names[index]
        command('plugin.install',path=str(folder / (name+'.wasm')))
        command('layer.duplicate',name=catalog['specs'][index]['name'])
        values = {key:catalog['options'].get(value,value) for key,value in config['params'][index].items()}
        command('plugin.run',id='studio.paperlab.'+name.lower(),params=values)
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=source.parent) as temp:
        interim = Path(temp) / 'stack.pcraft'
        subprocess.run(args+['--out',str(interim)],check=True,stdout=subprocess.DEVNULL)
        layers = json.loads(subprocess.check_output([cli,'info',str(interim)]))['layers']
        args = [cli,'run',str(interim)]
        for layer in layers[1:]:
            if layer['visible']:
                command('layer.hideLayers',layer=layer['id'])
        subprocess.run(args+['--out',str(dest)],check=True,stdout=subprocess.DEVNULL)
    return dest


if __name__ == '__main__':
    if len(sys.argv)==3:
        print(make(Path(sys.argv[1]).resolve(),Path(sys.argv[2])))
    else:
        from tkinter import Tk, filedialog, messagebox
        Tk().withdraw()
        source = filedialog.askopenfilename(title='选择原图',filetypes=[('图片','*.png *.jpg *.jpeg *.webp')])
        if source:
            recipe = filedialog.askopenfilename(title='选择 PaperLab 配方',filetypes=[('配方','*.json')])
            if recipe:
                try:
                    messagebox.showinfo('工程已保存',str(make(Path(source),Path(recipe))))
                except Exception as error:
                    messagebox.showerror('未能生成工程',str(error))

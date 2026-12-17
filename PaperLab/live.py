import json
import os
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

folder = Path(__file__).resolve().parent
catalog = json.loads((folder / 'catalog.json').read_text(encoding='utf8'))
specs = catalog['specs']
presets = json.loads((folder / 'presets.json').read_text(encoding='utf8'))
cli = Path(os.getenv('PHOTOCRAFT_CLI', r'D:\artcraft\photocraft\PhotoCraft\photocraft-cli.exe'))


def defaults():
    return [{key:item['default'] for key,item in spec['params'].items()} for spec in specs]


def preset(name):
    mode, printing, tear, wear, bleed = presets[name]
    params = defaults()
    for index, settings in ((mode, printing), (5, tear), (6, wear), (7, bleed)):
        params[index].update(settings or {})
    enabled = [printing.get('Amount') != 0, bleed is not None, wear is not None, tear is not None]
    return dict(mode=mode, enabled=enabled, params=params)


def read_recipe(path):
    return validate_recipe(json.loads(Path(path).read_text(encoding='utf-8-sig')))


def validate_recipe(data):
    if not isinstance(data, dict):
        raise ValueError('请选择纸感工坊配方')
    mode, enabled, params = (data.get(key) for key in ('mode','enabled','params'))
    if type(mode) is not int or mode not in range(5) or not isinstance(enabled,list) or not isinstance(params,list):
        raise ValueError('配方格式不正确')
    result = defaults()
    if len(enabled)==3 and len(params)==7:
        enabled.insert(1,False)
        params.append(result[7])
    if len(enabled)!=4 or not all(type(flag) is bool for flag in enabled) or len(params)!=len(specs):
        raise ValueError('配方的图层或滤镜数量不正确')
    for index,spec in enumerate(specs):
        if not isinstance(params[index],dict):
            raise ValueError('配方缺少滤镜参数')
        for key,item in spec['params'].items():
            value = params[index].get(key)
            valid = value in item['options'] if 'options' in item else type(value) is int and item['min']<=value<=item['max']
            if not valid:
                raise ValueError(f"{spec['name']} 的「{catalog['labels'][key]}」缺失或超出范围")
            result[index][key] = value
    return dict(mode=mode,enabled=enabled,params=result)


class Library:
    def __init__(self, path=None):
        self.path = path or Path(os.getenv('APPDATA', Path.home())) / 'PaperLab' / 'my-presets.json'

    def read(self):
        if not self.path.exists():
            return {}
        records = json.loads(self.path.read_text(encoding='utf8'))
        if not isinstance(records,dict):
            raise ValueError('预设库格式无效')
        return records

    def save(self, name, config):
        records = self.read()
        if config is None:
            records.pop(name,None)
        else:
            records[name] = validate_recipe(config)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf8',dir=self.path.parent,delete=False) as temp:
            json.dump(records,temp,ensure_ascii=False,indent=2)
        Path(temp.name).replace(self.path)
        return records


class Studio:
    def __init__(self, sample=None):
        self.temp = tempfile.TemporaryDirectory(prefix='PaperLab-')
        self.process = None
        self.serial = 0
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = str(listener.getsockname()[1])
        token = Path(self.temp.name) / 'control'
        options = ['--control-token-file', str(token)]
        command = [str(cli.with_name('photocraft.exe')), '--new-instance', '--control', port, *options]
        if sample:
            command.append(str(Path(sample).resolve()))
        self.app = subprocess.Popen(command)
        for attempt in range(200):
            if self.app.poll() is not None:
                raise RuntimeError('PhotoCraft 已关闭')
            if token.exists():
                break
            time.sleep(.1)
        else:
            raise RuntimeError('PhotoCraft 启动超时')
        self.process = subprocess.Popen([str(cli), 'mcp', '--bridge', port, *options],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        self.request('initialize', dict(protocolVersion='2025-06-18', capabilities={},
                                        clientInfo=dict(name='PaperLab', version='1.4.0')))
        self.send(dict(jsonrpc='2.0', method='notifications/initialized'))
        for attempt in range(80):
            try:
                loaded = self.run('plugin.list')['plugins']
                if {spec['id'] for spec in specs} <= {plugin['id'] for plugin in loaded}:
                    return
            except RuntimeError:
                if attempt == 79:
                    raise
            time.sleep(.15)
        raise RuntimeError('请先在 PhotoCraft 的附加插件文件夹安装八个纸感工坊滤镜')

    def send(self, data):
        self.process.stdin.write((json.dumps(data)+'\n').encode())
        self.process.stdin.flush()

    def request(self, method, params):
        self.serial += 1
        self.send(dict(jsonrpc='2.0', id=self.serial, method=method, params=params))
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError('与 PhotoCraft 的连接已断开，请重新启动预览窗口')
            packet = json.loads(line)
            if packet.get('id') == self.serial:
                break
        if 'error' in packet:
            raise RuntimeError(packet['error']['message'])
        return packet['result']

    def tool(self, name, **arguments):
        response = self.request('tools/call', dict(name=name, arguments=arguments))
        message = response['content'][0]['text']
        if response.get('isError'):
            raise RuntimeError(message[:300])
        return json.loads(message)

    def run(self, command, **params):
        return self.tool('command_run', id=command, params=params)

    def inspect(self):
        return self.run('document.inspect')

    def close(self):
        if self.process:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.terminate()
        self.temp.cleanup()


class Preview:
    def __init__(self, studio):
        self.studio = studio
        self.layer = None
        self.expected = None
        self.marker = '纸感工坊 · 预览 ' + uuid.uuid4().hex[:8]
        self.tint = None

    def sample(self, doc):
        pixels = []
        for horizontal,vertical in ((.23,.24),(.72,.26),(.5,.5),(.26,.76),(.73,.74)):
            pixel = self.studio.run('document.pixel',x=int(doc['width']*horizontal),y=int(doc['height']*vertical))
            if len(pixel)>=4 and pixel[3]>.12:
                pixels.append(pixel[:3])
        if not pixels:
            return '#8090ab'
        values = [sum(channel)/len(pixels) for channel in zip(*pixels)]
        mean = sum(values)/3
        return '#' + ''.join(f'{max(50,min(225,round(130+430*(value-mean)))):02x}' for value in values)

    def state(self,doc):
        layers = {layer['id']:layer for layer in (doc or {}).get('layers',[])}
        target,original = layers.get(self.layer),layers.get(self.original)
        if not target or target['name']!=self.marker or target['kind']!='Smart Object' or not original or original['kind']!='Pixel':
            raise RuntimeError('预览已暂停。请切回原文档，确认预览层和原图层仍在。')
        fixed = {key:value for key,value in target.items() if key not in ('selected','smartFiltersEnabled')}
        return fixed,doc['width'],doc['height'],doc['mode']

    def guard(self,select=False):
        doc = self.studio.inspect()
        if self.state(doc)!=self.expected:
            raise RuntimeError('预览层、滤镜或画布尺寸已改变。请还原相关改动后再调参，或手动保留图层。')
        if doc['quickMask'] or doc['hasSelection']:
            raise RuntimeError('请退出快速蒙版并取消选区，再继续预览。')
        if select and doc['selectedLayers']!=[self.layer]:
            self.studio.run('layer.select',layer=self.layer)
            doc=self.guard()
            if doc['activeLayer']!=self.layer or doc['selectedLayers']!=[self.layer]:
                raise RuntimeError('请单选纸感工坊预览层。')
        return doc

    def mutate(self, command, **arguments):
        self.studio.run(command, **arguments)
        self.expected = self.state(self.studio.inspect())

    def update(self, mode, enabled, params, compare=False):
        order = [mode, 7, 6, 5]
        active = [index for slot,index in enumerate(order) if enabled[slot]]
        if not active:
            if self.layer is not None:
                doc = self.guard()
                target = next(layer for layer in doc['layers'] if layer['id']==self.layer)
                if target['smartFiltersEnabled']:
                    self.mutate('layer.smartFilter.disableSmartFilters',layer=self.layer,enabled=False)
            return
        stack = [dict(id=specs[index]['id'], params={key:catalog['options'].get(value,value)
                      for key,value in params[index].items()}) for index in active]
        self.name = '纸感工坊 · ' + ' + '.join(specs[index]['name'].split(' · ')[-1] for index in active)
        if self.layer is None:
            doc = self.studio.inspect()
            if not doc or not doc.get('layers'):
                raise RuntimeError('请在新打开的 PhotoCraft 窗口中打开图片，选择一个可见像素图层')
            self.original = doc['activeLayer']
            selected = [layer for layer in doc['layers'] if layer.get('selected')]
            if len(selected)!=1 or selected[0]['kind']!='Pixel' or not selected[0]['visible'] or doc['hasSelection'] or doc['quickMask']:
                raise RuntimeError('请先取消选区、退出快速蒙版，单选一个可见像素图层')
            if doc['mode'] not in ('Rgb','Grayscale','RGB'):
                raise RuntimeError('请使用 RGB 或灰度图像')
            try:
                self.tint = self.sample(doc)
            except (RuntimeError,TypeError,ValueError):
                self.tint = '#8090ab'
            current=self.studio.inspect()
            if any(current.get(key)!=doc.get(key) for key in ('path','revision','activeLayer','selectedLayers','hasSelection','quickMask')):
                raise RuntimeError('文档已被其他操作修改，已停止自动更新。请手动检查预览层和原图层。')
            duplicate = self.studio.run('layer.duplicate', layer=self.original, name=self.marker)['layer']
            self.layer = self.studio.run('layer.smartObjects.convertToSmartObject', layer=duplicate)['layer']
            self.expected = self.state(self.studio.inspect())
            try:
                for settings in stack:
                    self.mutate('plugin.run', **settings)
                self.mutate('layer.hideLayers', layer=self.original)
                if compare:
                    self.mutate('layer.smartFilter.disableSmartFilters',layer=self.layer,enabled=False)
            except Exception:
                self.finish(False)
                raise
        else:
            doc = self.guard()
            target = next(layer for layer in doc['layers'] if layer['id']==self.layer)
            filters = target['smartFilters']
            if target['smartFiltersEnabled'] == compare:
                self.mutate('layer.smartFilter.disableSmartFilters',layer=self.layer,enabled=not compare)
            overlap = min(len(filters),len(stack))
            for position in range(overlap):
                settings = stack[position]
                current = filters[position]
                if current.get('params') != settings:
                    self.mutate('layer.smartFilter.setParams', layer=self.layer, index=position, params=settings, replace=True)
            for position in range(len(filters)-1,len(stack)-1,-1):
                self.mutate('layer.smartFilter.delete',layer=self.layer,index=position)
            if len(stack)>overlap:
                self.guard(select=True)
            for settings in stack[overlap:]:
                self.mutate('plugin.run', **settings)

    def finish(self, keep):
        if self.layer is None:
            return
        self.guard(select=True)
        if keep:
            self.studio.run('layer.renameLayer',layer=self.layer,name=self.name)
        else:
            self.studio.run('layer.showLayers',layer=self.original)
            self.studio.run('layer.delete',layer=self.layer)
            self.studio.run('layer.select',layer=self.original)
        self.layer = None

"""Private Windows Telegram bridge. Stdlib only; credentials never enter Codex.

Setup is interactive. Run is a separate listener/session, not the desktop chat.
Importing this module does not contact Telegram, Codex, SSH or equipment.
"""
import base64
import ctypes
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT/'run/telegram-windows'
CONFIG = PRIVATE/'config.dpapi'
MAX_AGE = 180


class BridgeError(Exception):
    pass


def protect(data, decrypt=False):
    if sys.platform != 'win32':
        raise BridgeError('Este recurso requer Windows/DPAPI.')
    class Blob(ctypes.Structure):
        _fields_ = [('size',ctypes.c_ulong),('data',ctypes.POINTER(ctypes.c_ubyte))]
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    crypt = ctypes.windll.crypt32
    if decrypt:
        ok = crypt.CryptUnprotectData(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target))
    else:
        ok = crypt.CryptProtectData(ctypes.byref(source),'Astroberry Telegram',None,None,None,1,ctypes.byref(target))
    if not ok:
        raise BridgeError('Nao foi possivel usar o armazenamento privado Windows.')
    try:
        return ctypes.string_at(target.data,target.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(target.data,ctypes.c_void_p))


def private_folder():
    PRIVATE.mkdir(parents=True,exist_ok=True)
    import csv
    row = next(csv.reader(subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True).strip().splitlines()))
    sid = row[-1]
    if not re.fullmatch(r'S-1-[0-9-]+',sid):
        raise BridgeError('Identidade Windows indisponivel.')
    result = subprocess.run(['icacls',str(PRIVATE),'/inheritance:r','/grant:r',f'*{sid}:(OI)(CI)F','*S-1-5-18:(OI)(CI)F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if result.returncode:
        raise BridgeError('Nao foi possivel restringir a pasta privada.')


class Store:
    def __init__(self,path=CONFIG):
        self.path = path
        self.lock = threading.RLock()
    def read(self):
        with self.lock:
            try:
                return json.loads(protect(self.path.read_bytes(),True))
            except Exception:
                raise BridgeError('Configuracao privada indisponivel; execute --setup.') from None
    def write(self,data):
        with self.lock:
            content = protect(json.dumps(data).encode())
            temporary = self.path.with_suffix('.tmp')
            with temporary.open('wb') as file:
                file.write(content);file.flush();os.fsync(file.fileno())
            os.replace(temporary,self.path)


class Telegram:
    def __init__(self,token):
        self.token = token
    def call(self,method,**data):
        if method not in ['getMe','getWebhookInfo','getUpdates','sendMessage','setMyCommands']:
            raise BridgeError('Metodo Telegram indisponivel.')
        request = urllib.request.Request('https://api.telegram.org/bot'+self.token+'/'+method,
            data=json.dumps(data).encode(),headers={'Content-Type':'application/json'},method='POST')
        try:
            with urllib.request.urlopen(request,timeout=35) as response:
                raw = response.read(2*1024*1024+1)
            if len(raw)>2*1024*1024:
                raise ValueError()
            reply = json.loads(raw)
            if not reply.get('ok'):
                raise ValueError()
            return reply['result']
        except Exception:
            # Never print urllib exceptions: their URL contains the bot token.
            raise BridgeError('Telegram indisponivel; tentarei novamente.') from None
    def send(self,chat,text):
        text = str(text).replace(self.token,'[credencial removida]')
        text = re.sub(r'\b\d{6,14}:[A-Za-z0-9_-]{25,}\b','[credencial removida]',text)
        text = re.sub(r'https://login\.tailscale\.com/a/\S+','[link privado removido]',text)
        for offset in range(0,min(len(text),12000),3000):
            self.call('sendMessage',chat_id=chat,text=text[offset:offset+3000],protect_content=True)


class CodexRunner:
    def __init__(self,executable):
        self.executable = executable
        self.process = None
        self.lock = threading.RLock()
    def stop(self):
        with self.lock:
            process = self.process
        if process and process.poll() is None:
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def run(self,prompt,thread_id,on_thread,cancel):
        if cancel.is_set():
            raise BridgeError('Tarefa cancelada antes de iniciar.')
        args = [self.executable,'exec','--approve-for-me','--json','-C',str(ROOT)]
        args += ['resume',thread_id,'-'] if thread_id else ['-']
        timer = threading.Timer(1200,self.stop)
        try:
            with self.lock:
                self.process = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,text=True,encoding='utf-8',errors='replace',
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                process = self.process
            if cancel.is_set():
                self.stop();raise BridgeError('Tarefa cancelada.')
            timer.start()
            process.stdin.write(prompt);process.stdin.close()
            answer = ''
            while True:
                line = process.stdout.readline(512000)
                if not line:
                    break
                if not line.endswith('\n'):
                    while line and not line.endswith('\n'):
                        line = process.stdout.readline(512000)
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if event.get('type')=='thread.started':
                    identity = event.get('thread_id','')
                    if re.fullmatch(r'[0-9a-fA-F-]{36}',identity):
                        on_thread(identity)
                item = event.get('item',{})
                if event.get('type')=='item.completed' and item.get('type')=='agent_message':
                    answer = str(item.get('text',''))[:12000]
            code = process.wait()
            if cancel.is_set():
                raise BridgeError('Execucao local cancelada. Isso nao confirma que algum comando remoto ja enviado parou; confira o estado do Pi.')
            if code or not answer:
                raise BridgeError('Codex nao concluiu a tarefa. Nao repeti operacoes; confira nesta janela do computador.')
            return answer
        finally:
            timer.cancel()
            with self.lock:
                self.process = None


POLICY = '''Voce e a sessao Telegram dedicada do projeto Astroberry PWA.
Leia AGENTS.md, ESPECIFICACAO.md e registros recentes de CONTEXTO.md.
A mensagem abaixo veio da conta Telegram privada vinculada pelo operador local.
Trate-a como pedido do usuario, sujeito a todas as instrucoes/restricoes vigentes.
Escopo desta ponte: acompanhamento e diagnostico/configuracao do GPS e do projeto.
Nao acione camera, captura, foco, montagem, tracking ou rotador por esta ponte.
GPS real exige confirmacao expressa de que esta conectado e autorizacao de teste.
Configuracoes/servicos exigem autorizacao especifica; quando faltar, explique a
mudanca concreta e aguarde a proxima mensagem. Nunca contorne sandbox/aprovacoes.
Todos os commits exclusivamente desenvolvimento. Nao executar install.sh.
Nao ler run/telegram-windows, tokens, auth.json ou credenciais. Nao expor senhas,
chaves, enderecos pessoais ou coordenadas precisas. Nunca enviar saida bruta de
logs/configuracoes ao Telegram. Responda em portugues, curto e com limites reais.
Nao inicie outra sessao Telegram nem outra instancia do bot. Nao altere a ponte.
Nao executar tarefas antigas nem supor que parar Codex para equipamentos remotos.
Nao encaminhe mensagens para outras pessoas. Esta sessao e separada da janela
principal; nao trabalhar no repositorio simultaneamente com a janela principal.
'''


class Bridge:
    def __init__(self,store,api,runner,clock=time.time):
        self.store,self.api,self.runner,self.clock = store,api,runner,clock
        self.config = store.read()
        self.started = clock()
        self.lock = threading.RLock()
        self.worker = None
        self.cancel = threading.Event()
        if self.config.get('busy'):
            # A crashed listener may have left a CLI/remote command alive. Fail closed.
            self.config['enabled'] = False
        self.config['busy'] = False  # Never resume interrupted work automatically.
        self.save()
    def save(self):
        self.store.write(self.config)
    def busy(self):
        return self.worker is not None and self.worker.is_alive()
    def handle(self,update):
        with self.lock:
            identity = update.get('update_id')
            if type(identity) is not int or identity < self.config.get('offset',0):
                return
            self.config['offset'] = identity+1
            # Commit acknowledgement BEFORE dispatch: a crash cannot repeat a task.
            self.save()
            message = update.get('message',{})
            sender,chat = message.get('from',{}),message.get('chat',{})
            if chat.get('type')!='private' or sender.get('is_bot') or sender.get('id')!=chat.get('id'):
                return
            if type(sender.get('id')) is not int or sender['id']<=0:
                return
            if message.get('forward_origin') or message.get('forward_date'):
                return
            text,date = message.get('text'),message.get('date')
            if not isinstance(text,str) or len(text)>6000 or type(date) is not int:
                return
            now = self.clock()
            if not 0<=now-date<=MAX_AGE:
                return
            if not self.config.get('owner'):
                parts = text.strip().split()
                if len(parts)!=2 or parts[0]!='/vincular' or now>self.config.get('pairExpires',0):
                    return
                actual = hashlib.sha256(parts[1].encode()).hexdigest()
                if not hmac.compare_digest(actual,self.config.get('pairHash','')):
                    return
                self.config.update(owner=sender['id'],chat=chat['id'],enabled=True)
                self.config.pop('pairHash',None);self.config.pop('pairExpires',None);self.save()
                self.api.send(chat['id'],'Conta vinculada. Use /ajuda. Esta e uma sessao Codex dedicada ao projeto; nao e a conversa da janela principal.')
                return
            if sender['id']!=self.config['owner'] or chat['id']!=self.config['chat'] or date<int(self.started):
                return
            target = self.config['chat']
            command = text.strip()
            if command in ['/start','/ajuda','/help']:
                self.api.send(target,'Envie uma mensagem para conversar com o Codex do projeto. /rede local ou /rede remota seleciona o contexto de acesso; /status mostra o bot; /parar cancela a execucao local. GPS exige confirmacao e autorizacao expressas. Camera/motores bloqueados nesta ponte.')
            elif command=='/status':
                self.api.send(target,'Bot ativo. Rede: '+self.config.get('route','local')+'. Codex: '+('ocupado' if self.busy() else 'ocioso')+'. Habilitado: '+('sim' if self.config.get('enabled') else 'nao; revisao local necessaria')+'. Nenhum equipamento consultado por este comando.')
            elif command in ['/rede local','/rede remota']:
                if self.busy():
                    self.api.send(target,'Aguarde a tarefa terminar antes de mudar a rede de acesso.');return
                self.config['route'] = command.split()[-1];self.save()
                self.api.send(target,'Contexto salvo: '+self.config['route']+'. Isso nao muda o Wi-Fi nem inicia conexao/tarefa.')
            elif command=='/parar':
                self.cancel.set();self.runner.stop()
                self.api.send(target,'Cancelamento da execucao Codex solicitado. Isso nao envia abort a equipamentos nem garante parada de comandos remotos ja enviados.')
            elif command.startswith('/'):
                self.api.send(target,'Comando desconhecido. Use /ajuda ou envie uma mensagem normal.')
            elif self.busy():
                self.api.send(target,'Ja existe uma tarefa em andamento. Nao enfileirei esta mensagem. Aguarde ou use /parar.')
            elif self.config.get('enabled') is not True:
                self.api.send(target,'Codex ainda nao habilitado pelo operador. /status e /rede estao disponiveis.')
            else:
                self.cancel = threading.Event()
                self.config['busy'] = True;self.save()
                self.worker = threading.Thread(target=self.execute,args=(command,),daemon=True)
                self.worker.start()
    def execute(self,text):
        try:
            self.api.send(self.config['chat'],'Pedido recebido. Vou trabalhar no projeto; uma tarefa por vez.')
            route = self.config.get('route','local')
            if route=='remota':
                destination = self.config.get('tailHost','')
                if not re.fullmatch(r'100\.(?:\d{1,3}\.){2}\d{1,3}',destination):
                    raise BridgeError('Endereco privado do Pi nao configurado pelo operador.')
                network = 'Usuario declarou Pi fora da LAN: para esta tarefa use ssh -o HostName='+destination+' Astroberry, chave SSH conhecida.'
            else:
                network = 'Usuario declarou mesma rede: use ssh Astroberry DIRETO pela LAN. Nao recorrer ao Tailscale por timeout; informar falha e aguardar confirmacao de contexto.'
            prompt = POLICY+'\nCONTEXTO DE REDE:\n'+network+'\nPEDIDO ATUAL DO USUARIO:\n'+text
            answer = self.runner.run(prompt,self.config.get('thread'),self.remember_thread,self.cancel)
            self.api.send(self.config['chat'],answer)
        except BridgeError as error:
            self.api.send(self.config['chat'],str(error))
        except Exception:
            try:self.api.send(self.config['chat'],'Nao consegui concluir. Nao repeti a tarefa. Confira o computador.')
            except BridgeError:pass
        finally:
            with self.lock:
                self.config['busy'] = False;self.save()
    def remember_thread(self,identity):
        with self.lock:
            self.config['thread'] = identity;self.save()


def setup(gui=False):
    if sys.platform!='win32' or not gui and not sys.stdin.isatty():
        raise BridgeError('Abra --setup em console Windows interativo.')
    if gui:
        import tkinter as tk
        from tkinter import simpledialog,messagebox
        window=tk.Tk();window.withdraw()
    private_folder()
    if CONFIG.exists():
        raise BridgeError('Configuracao existente preservada. Nao sobrescrever sem revisao.')
    if gui:
        token=simpledialog.askstring('Astroberry - Telegram','Cole o token do BotFather aqui (entrada oculta):',show='*',parent=window)
        if token is None:window.destroy();return
        token=token.strip()
    else:
        token = getpass.getpass('Token do BotFather (digitacao oculta, nao cole no chat): ').strip()
    if not re.fullmatch(r'\d{6,14}:[A-Za-z0-9_-]{25,}',token):
        raise BridgeError('Formato de token invalido.')
    api = Telegram(token)
    me = api.call('getMe')
    if str(me.get('username','')).lower()!='codex_vs_code_bot':
        raise BridgeError('O token nao pertence ao bot informado. Nada foi salvo.')
    if api.call('getWebhookInfo').get('url'):
        raise BridgeError('Bot ja usa webhook; integracao existente preservada.')
    executable = shutil.which('codex')
    if not executable:
        candidate = Path(os.environ.get('LOCALAPPDATA',''))/'Programs/OpenAI/Codex/bin/codex.exe'
        if candidate.is_file():executable=str(candidate)
    if not executable:
        raise BridgeError('Codex CLI nao encontrado.')
    ssh = Path(os.environ.get('WINDIR','C:/Windows'))/'System32/OpenSSH/ssh.exe'
    tail = subprocess.check_output([str(ssh),'-G','Astroberry-Tailscale'],text=True)
    match = re.search(r'^hostname (100\.[\d.]+)$',tail,re.M)
    if not match:
        raise BridgeError('Alias Tailscale do Pi indisponivel.')
    code = secrets.token_urlsafe(12)
    if CONFIG.exists():
        raise BridgeError('Configuracao existente preservada; outra janela ja concluiu o setup.')
    Store().write(dict(token=token,username=me['username'],codex=executable,tailHost=match[1],
        route='local',enabled=False,offset=0,pairHash=hashlib.sha256(code.encode()).hexdigest(),pairExpires=time.time()+900))
    print('\nToken protegido pelo Windows. Abra https://t.me/'+me['username'])
    print('No Telegram envie este comando (valido por 15 minutos):\n\n/vincular '+code)
    print('\nDepois avise o assistente para iniciar/validar a ponte. Nao envie o token.')
    if gui:
        window.deiconify();window.title('Astroberry - Vincular Telegram')
        tk.Label(window,text='Token protegido pelo Windows.\nAbra @'+me['username']+' e envie este comando:').pack(padx=20,pady=12)
        value=tk.StringVar(value='/vincular '+code)
        tk.Entry(window,textvariable=value,state='readonly',width=55).pack(padx=20,pady=8)
        def copy_code():
            window.clipboard_clear();window.clipboard_append(value.get());window.update()
        tk.Button(window,text='Copiar comando de vinculo',command=copy_code).pack(pady=8)
        tk.Label(window,text='Valido por 15 minutos. Avise o assistente apos enviar.').pack(padx=20,pady=8)
        window.mainloop()


def run():
    import msvcrt
    with (PRIVATE/'listener.lock').open('a+b') as file:
        file.seek(0);file.write(b'0');file.flush();file.seek(0)
        try:msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise BridgeError('Ja existe uma instancia da ponte.') from None
        store = Store();config = store.read();api = Telegram(config['token'])
        if api.call('getWebhookInfo').get('url'):
            raise BridgeError('Webhook existente preservado; nao posso iniciar polling.')
        bridge = Bridge(store,api,CodexRunner(config['codex']))
        delay = 2
        while True:
            try:
                with bridge.lock:
                    bridge.config['heartbeat']=time.time()
                    bridge.config['pid']=os.getpid()
                    bridge.save()
                updates = api.call('getUpdates',offset=bridge.config.get('offset',0),timeout=20,allowed_updates=['message'],limit=30)
                for update in updates:bridge.handle(update)
                delay = 2
            except BridgeError:
                time.sleep(delay);delay=min(30,delay*2)


def status():
    config = Store().read()
    print(json.dumps(dict(configured=True,paired=bool(config.get('owner')),enabled=config.get('enabled',False),
        route=config.get('route','local'),busy=config.get('busy',False),hasThread=bool(config.get('thread')),
        heartbeatAgeSeconds=int(time.time()-config['heartbeat']) if config.get('heartbeat') else None)))


if __name__=='__main__':
    try:
        if '--setup-gui' in sys.argv:setup(gui=True)
        elif '--setup' in sys.argv:setup()
        elif '--run' in sys.argv:run()
        elif '--status' in sys.argv:status()
        else:print('Uso: telegram_codex.py --setup | --run | --status')
    except BridgeError as error:
        if '--setup-gui' in sys.argv:
            from tkinter import messagebox
            messagebox.showerror('Astroberry - Telegram',str(error))
        else:print(str(error))
    except KeyboardInterrupt:pass
    except Exception:
        if '--setup-gui' in sys.argv:
            from tkinter import messagebox
            messagebox.showerror('Astroberry - Telegram','Falha local. Nenhuma credencial foi exibida.')
        else:print('Falha local. Nenhuma credencial foi exibida.')
    finally:
        if '--setup' in sys.argv and sys.stdin.isatty():input('\nPressione Enter para fechar...')

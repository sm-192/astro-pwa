"""Read-only capture browser and streaming ZIP. No access outside capture root."""
from pathlib import Path
import io
import os
import stat
import zipfile


class FileError(Exception):
    def __init__(self, code, status=400):
        super().__init__(code)
        self.code, self.status = code, status


class Drain(io.RawIOBase):
    """Non-seekable ZIP sink; drain after each input chunk, never buffer a ZIP."""
    def __init__(self):
        self.chunks = []
        self.position = 0

    def writable(self):
        return True

    def write(self, value):
        self.chunks.append(bytes(value))
        self.position += len(value)
        return len(value)

    def tell(self):
        return self.position

    def drain(self):
        chunks, self.chunks = self.chunks, []
        yield from chunks


class CaptureFiles:
    def __init__(self, root, blocked=lambda: None):
        self.root = Path(root)
        self.blocked = blocked

    def parts(self, value):
        if not isinstance(value, str) or len(value) > 1024 or '\\' in value or ':' in value or any(ord(c) < 32 for c in value):
            raise FileError('invalid-path')
        if not value:
            return ()
        parts = value.split('/')
        if value.startswith('/') or any(not p or p.startswith('.') for p in parts):
            raise FileError('invalid-path')
        return tuple(parts)

    def directory(self, value):
        parts = self.parts(value)
        fd = None
        try:
            fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            for part in parts:
                next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = next_fd
            return fd
        except OSError:
            if fd is not None:
                os.close(fd)
            raise FileError('folder-unavailable', 404) from None

    def busy(self, path):
        current = self.blocked()
        return bool(current and (path == current or path.startswith(current + '/')))

    def listing(self, path=''):
        self.parts(path)
        if not path and not self.root.exists():
            return dict(path='', entries=[], available=True, root='Astroberry-Capturas')
        fd = self.directory(path)
        entries = []
        try:
            for name in os.listdir(fd):
                if name.startswith('.'):
                    continue
                try:
                    relative = '/'.join(filter(None, [path, name]))
                    self.parts(relative)
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    kind = 'directory' if stat.S_ISDIR(info.st_mode) else 'file' if stat.S_ISREG(info.st_mode) else None
                    if kind:
                        entries.append(dict(name=name, path=relative, kind=kind,
                                            size=info.st_size if kind == 'file' else None,
                                            modified=int(info.st_mtime * 1000), busy=self.busy(relative)))
                except (OSError, FileError):
                    continue
                if len(entries) > 20000:
                    raise FileError('too-many-files', 413)
        finally:
            os.close(fd)
        return dict(path=path, root='Astroberry-Capturas', available=True,
                    entries=sorted(entries, key=lambda x: (x['kind'] != 'directory', x['name'].casefold())))

    def open_file(self, path, allow_completed=False):
        parts = self.parts(path)
        if not parts or self.busy(path) and not allow_completed:
            raise FileError('capture-writing', 409)
        fd = self.directory('/'.join(parts[:-1]))
        file_fd = None
        try:
            file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                raise OSError()
            return os.fdopen(file_fd, 'rb')
        except OSError:
            if file_fd is not None:
                os.close(file_fd)
            raise FileError('file-unavailable', 404) from None
        finally:
            os.close(fd)

    def manifest(self, paths):
        if not isinstance(paths, list) or not 1 <= len(paths) <= 128:
            raise FileError('invalid-selection')
        files, seen, skipped = [], set(), 0
        pending = list(paths)
        while pending:
            path = pending.pop()
            self.parts(path)
            if path in seen:
                continue
            seen.add(path)
            if len(seen) > 20000:
                raise FileError('too-many-files', 413)
            if self.busy(path):
                skipped += 1
                continue
            try:
                listing = self.listing(path)
            except FileError as error:
                if error.code != 'folder-unavailable':
                    raise
                with self.open_file(path) as source:
                    info = os.fstat(source.fileno())
                    files.append(dict(path=path, size=info.st_size, modified=info.st_mtime_ns))
            else:
                pending.extend(e['path'] for e in listing['entries'])
        if not files:
            raise FileError('no-completed-files', 409)
        return files, skipped

    def archive(self, files):
        sink = Drain()
        # Captures are already compressed or large FITS: avoid spending Pi CPU on ZIP deflate.
        with zipfile.ZipFile(sink, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
            for item in files:
                with self.open_file(item['path']) as source:
                    info = os.fstat(source.fileno())
                    if info.st_size != item['size'] or info.st_mtime_ns != item['modified']:
                        raise FileError('file-changed', 409)
                    with archive.open(item['path'], 'w', force_zip64=True) as entry:
                        while True:
                            chunk = source.read(256 * 1024)
                            if not chunk:
                                break
                            entry.write(chunk)
                            yield from sink.drain()
                    yield from sink.drain()
        yield from sink.drain()

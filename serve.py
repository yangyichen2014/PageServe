# -*- coding: utf-8 -*-
"""Serve HTML files on 127.0.0.1 with the Python standard library only.

Usage:
    python serve.py                 serve the folder containing this script
    python serve.py path/to/file.html   serve that file's folder and open the file
    python serve.py some_dir        serve some_dir
    python serve.py -p 5500         use port 5500
    python serve.py --no-open       do not launch the browser
"""
import argparse
import functools
import os
import socket
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HOST = '127.0.0.1'
DEFAULT_PORT = 8000


class Handler(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store, must-revalidate')
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stdout.write('  %s %s\n' % (self.address_string(), fmt % args))
        sys.stdout.flush()


def resolve_target(target, script_dir):
    if not target:
        return script_dir, '/'
    path = os.path.abspath(target)
    if os.path.isdir(path):
        return path, '/'
    if os.path.isfile(path):
        name = os.path.basename(path)
        return os.path.dirname(path), '/' + name
    sys.exit('路径不存在: %s' % target)


def bind_server(directory, port, handler_class=Handler, host=HOST):
    handler = functools.partial(handler_class, directory=directory)
    return ThreadingHTTPServer((host, port), handler)


def make_server(directory, port, strict_port):
    last_err = None
    for candidate in range(port, port + (1 if strict_port else 20)):
        try:
            return bind_server(directory, candidate), candidate
        except OSError as e:
            last_err = e
    sys.exit('端口 %d 无法绑定: %s' % (port, last_err))


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description='Serve HTML files on 127.0.0.1')
    parser.add_argument('target', nargs='?', help='HTML 文件或目录（默认脚本所在目录）')
    parser.add_argument('-p', '--port', type=int, default=DEFAULT_PORT, help='端口（默认 %d）' % DEFAULT_PORT)
    parser.add_argument('--no-open', action='store_true', help='不自动打开浏览器')
    args = parser.parse_args()

    directory, url_path = resolve_target(args.target, os.path.dirname(os.path.abspath(__file__)))
    server, port = make_server(directory, args.port, strict_port=args.port != DEFAULT_PORT)
    url = 'http://%s:%d%s' % (HOST, port, url_path)

    print('目录: %s' % directory, flush=True)
    print('地址: %s' % url, flush=True)
    print('按 Ctrl+C 停止服务\n', flush=True)

    if not args.no_open:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n已停止')
    finally:
        server.server_close()


if __name__ == '__main__':
    main()

# 第三方代码声明

本目录中的 `upstream_notify.py` 复制自：

- 仓库：https://github.com/yuriyoung997/cmcc-auto-signin
- 文件：`common.py` 中的推送通知相关函数
- 许可证：MIT License
- 版权所有：Copyright (c) 2026 qingwei0326

仅做了两处适配：用 Python 标准库 `urllib` 替代 `requests` 以避免新增依赖；把 `print` 告警改为日志。函数逻辑、注释与变量名保持原样。

原始 MIT 许可证全文：

```
MIT License

Copyright (c) 2026 qingwei0326

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

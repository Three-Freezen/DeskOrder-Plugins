using System;
using DeskOrder.PluginApi;

namespace CrashWidget;

/// <summary>自测台用：Initialize 一定抛异常，验证宿主崩溃兜底。</summary>
public sealed class CrashPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
        => throw new InvalidOperationException("intentional crash for the plugin lab");

    public void Shutdown() { }
}

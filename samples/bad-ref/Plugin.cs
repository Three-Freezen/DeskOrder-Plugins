using System;
using System.Windows;
using System.Windows.Controls;
using DeskOrder.PluginApi;

namespace BadRefWidget;

/// <summary>自测台用：引用宿主程序集，安装时必须被引用审计拒绝。</summary>
public sealed class BadRefPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
    {
        var version = DesktopZones.Helpers.AppVersion.Current; // 产生对 DeskOrder 的引用
        host.Widgets.Register(new PluginWidgetDescriptor
        {
            Id = "bad",
            DisplayName = "Bad " + version,
            CreateContent = _ => new TextBlock { Text = "should never load" }
        });
    }

    public void Shutdown() { }
}

using System;
using System.Globalization;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
using DeskOrder.PluginApi;

namespace MultikindDemo;

/// <summary>
/// 一个包多类型示例（API v4）：同一个 DLL、同一个 <see cref="IDeskOrderPlugin"/> 同时提供
/// 「桌面组件 + 工具命令」两类能力（<c>kind: "widget"</c>、<c>kinds: ["widget", "tool"]</c>）。
/// 两类能力都在同一次 <see cref="Initialize"/> 里注册到各自的注册表。
/// </summary>
public sealed class MultikindDemoPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
    {
        // 能力 1：桌面组件（widget）。宿主在组件页/右键菜单里列出这个描述符。
        host.Widgets.Register(new PluginWidgetDescriptor
        {
            Id = "mk-clock",
            DisplayName = "多类型时钟",
            DefaultSize = new Size(300, 160),
            MinSize = new Size(180, 90),
            CreateContent = CreateContent
        });

        // 能力 2：工具命令（tool）。宿主在托盘/面板/分区右键的「插件工具」子菜单里列出来，
        // 也可以由用户分配全局热键；不画任何界面。
        host.Tools.Register(new PluginToolCommand
        {
            Id = "stamp",
            DisplayName = "敲图章",
            Description = "把当前时间写进剪贴板",
            Menus = PluginToolSurface.Menus,
            Execute = ctx =>
            {
                // 宿主在 UI 线程调用命令，剪贴板可以安全使用。
                var stamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture);
                Clipboard.SetText(stamp);
                ctx.Settings.Set("last_stamp", stamp);
                ctx.Notify("敲图章", stamp);
                return Task.CompletedTask;
            }
        });

        host.Log.Info($"multikind demo registered, api v{host.ApiVersion}");
    }

    public void Shutdown() { }

    static FrameworkElement CreateContent(PluginWidgetContext ctx)
    {
        var text = new TextBlock
        {
            Text = "多类型示例\n" + DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture),
            FontSize = 16,
            Foreground = ctx.Foreground,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center
        };
        var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        timer.Tick += (_, _) =>
            text.Text = "多类型示例\n" + DateTime.Now.ToString("HH:mm:ss", CultureInfo.InvariantCulture);
        timer.Start();
        text.Unloaded += (_, _) => timer.Stop();
        return text;
    }
}

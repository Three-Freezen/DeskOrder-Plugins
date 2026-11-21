using System;
using System.Globalization;
using System.Threading.Tasks;
using System.Windows;
using DeskOrder.PluginApi;

namespace ToolDemo;

/// <summary>
/// 工具插件示例（API v3）：不画界面，只往宿主已有的菜单里加命令。
/// 演示：注册工具命令、插件级设置读写、托盘通知、UI 线程上的剪贴板操作。
/// </summary>
public sealed class ToolDemoPlugin : IDeskOrderPlugin
{
    IPluginHost? _host;

    public void Initialize(IPluginHost host)
    {
        _host = host;

        // 两条命令都可以被用户分配全局热键（与 Menus 无关），Menus 决定显示在哪些右键菜单里。
        host.Tools.Register(new PluginToolCommand
        {
            Id = "stamp",
            DisplayName = "复制时间戳",
            Description = "把当前时间写到剪贴板",
            Menus = PluginToolSurface.Menus,
            Execute = ctx =>
            {
                // 宿主在 UI 线程调用，Clipboard 可以安全使用。
                var stamp = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture);
                Clipboard.SetText(stamp);
                ctx.Settings.Set("last_stamp", stamp);
                ctx.Notify("复制时间戳", stamp);
                return Task.CompletedTask;
            }
        });

        host.Tools.Register(new PluginToolCommand
        {
            Id = "counter",
            DisplayName = "记录一次执行",
            Description = "演示/自测：把执行次数写进插件数据",
            Menus = PluginToolSurface.Menus,
            Execute = ctx =>
            {
                // Settings 是插件级键值存储；命令返回后宿主会再 Flush 一次，写进去的计数一定落盘。
                var runs = int.TryParse(ctx.Settings.Get("runs", "0"), out var previous) ? previous : 0;
                runs++;
                ctx.Settings.Set("runs", runs.ToString(CultureInfo.InvariantCulture));
                ctx.Settings.Set("last_run",
                    DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture));
                ctx.Log.Info($"counter run #{runs}");
                return Task.CompletedTask;
            }
        });

        host.Log.Info($"tool demo registered ({host.Tools.GetType().Name}), api v{host.ApiVersion}");
    }

    public void Shutdown()
    {
        _host = null;
    }
}

using DeskOrder.PluginApi;

namespace ThreeFreezen.ZoneBay;

/// <summary>示例分区坞插件：宿主提供坞窗口/吸附/展开，插件只画原生快捷栏样式的芯片条。</summary>
public sealed class ZoneBayPlugin : IDeskOrderPlugin
{
    public void Initialize(IPluginHost host)
    {
        host.ZoneBays.Register(new PluginZoneBayDescriptor
        {
            Id = "default",
            DisplayName = "分区坞",
            IconPath = "icon.png",
            Defaults = new PluginZoneBayDefaults
            {
                Edge = "Bottom",
                AutoHide = false,
                ExpandOnHover = true,
                ExpandMode = "Strip",
                EnableRestoreButton = true,
                FillColor = "#08000000",
                FillOpacity = 1.0,
                ChipFillColor = "#00FFFFFF",
                ChipOpacity = 1.0,
                IconColor = "",
                BorderColor = "#38FFFFFF",
                BorderThickness = 1.0,
                CornerRadius = 12,
                EnableLiquidGlass = true,
                GlassBlurAmount = 18,
                GlassTintOpacity = 50,
                GlassTintLuminosity = 100,
                GlassColorMode = "Default",
                GlassMaterial = ""
            },
            CreateContent = ctx => new ZoneBayStrip(ctx)
        });
    }

    public void Shutdown() { }
}

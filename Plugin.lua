local _, NS = ...
local api = _G.NextConnectAPI
if type(api) ~= "table" or api.apiMajor ~= 1 or type(api.RegisterPlugin) ~= "function" then return end

api.RegisterPlugin({
    id="jacknine.next.itemtree", logicalSourceId="farm:itemtree", title="ItemTree",
    version="1.0.0", apiMajor=1, minApiMinor=0,
    upstream={"ItemTree"}, interfaces={16001}, capabilities={"targetSource"},
}, NS.Adapter)

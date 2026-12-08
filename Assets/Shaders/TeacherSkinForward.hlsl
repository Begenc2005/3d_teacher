#ifndef UMMAN_TEACHER_SKIN_FORWARD_INCLUDED
#define UMMAN_TEACHER_SKIN_FORWARD_INCLUDED

// TeacherSkin.shader ileri geçişi. Lighting.hlsl'den sonra eklenir.

TEXTURE2D(_BaseMap);            SAMPLER(sampler_BaseMap);
TEXTURE2D(_BumpMap);            SAMPLER(sampler_BumpMap);
TEXTURE2D(_MetallicGlossMap);   SAMPLER(sampler_MetallicGlossMap);

struct Attributes
{
    float4 positionOS : POSITION;
    float3 normalOS   : NORMAL;
    float4 tangentOS  : TANGENT;
    float2 uv         : TEXCOORD0;
};

struct Varyings
{
    float4 positionCS : SV_POSITION;
    float2 uv         : TEXCOORD0;
    float3 positionWS : TEXCOORD1;
    half3  normalWS   : TEXCOORD2;
    half4  tangentWS  : TEXCOORD3; // w: bitanjant işareti
};

Varyings Vert(Attributes input)
{
    Varyings o;
    VertexPositionInputs pos = GetVertexPositionInputs(input.positionOS.xyz);
    VertexNormalInputs nrm = GetVertexNormalInputs(input.normalOS, input.tangentOS);
    o.positionCS = pos.positionCS;
    o.positionWS = pos.positionWS;
    o.uv = input.uv;
    o.normalWS = nrm.normalWS;
    real sign = input.tangentOS.w * GetOddNegativeScale();
    o.tangentWS = half4(nrm.tangentWS, sign);
    return o;
}

// uv dikdörtgenin (u0, v0, u1, v1) içinde mi? Boş dikdörtgen (u1 <= u0) hiçbir yeri kapsamaz.
half InRect(float2 uv, float4 r)
{
    return (half)(step(r.x, uv.x) * step(uv.x, r.z) * step(r.y, uv.y) * step(uv.y, r.w) * step(r.x + 1e-5, r.z));
}

half3 TeacherDirectLight(Light light, BRDFData brdf, half3 N, half3 V, half skin)
{
    half NdotL = dot(N, light.direction);
    half lambert = saturate(NdotL);
    // Wrap aydınlatma: ışık gölge sınırını biraz geçer (cildin yarı saydamlığı)
    half wrapped = saturate((NdotL + _Wrap) / (1.0h + _Wrap));
    half diffTerm = lerp(lambert, wrapped, skin);
    // Gölge sınırındaki sıcak/kırmızımsı bant
    half3 scatter = _ScatterColor.rgb * (_ScatterStrength * skin * saturate(wrapped - lambert));

    half atten = light.distanceAttenuation * light.shadowAttenuation;
    half3 radiance = light.color * atten;
    half3 diffuse = brdf.diffuse * (diffTerm.xxx + scatter);
    half3 specular = brdf.specular * DirectBRDFSpecular(brdf, N, light.direction, V) * lambert;
    return (diffuse + specular) * radiance;
}

half4 Frag(Varyings input) : SV_Target
{
    float2 uv = input.uv;
    float2 uvMain = uv * _BaseMap_ST.xy + _BaseMap_ST.zw;

    half4 baseSample = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uvMain) * _BaseColor;
    half4 msSample = SAMPLE_TEXTURE2D(_MetallicGlossMap, sampler_MetallicGlossMap, uvMain);
    half3 normalTS = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uvMain), _BumpScale);

    half skin = InRect(uv, _SkinRect);
    half eye = InRect(uv, _EyeRect) * (1.0h - skin);
    half silver = InRect(uv, _SilverRect) * (1.0h - skin) * (1.0h - eye);
    half mouth = (1.0h - skin) * (1.0h - eye) * (1.0h - silver);

    // Normal
    half3 normalWS = NormalizeNormalPerPixel(input.normalWS);
    half3 tangentWS = input.tangentWS.xyz;
    half3 bitangentWS = input.tangentWS.w * cross(normalWS, tangentWS);
    half3 N = NormalizeNormalPerPixel(TransformTangentToWorld(normalTS, half3x3(tangentWS, bitangentWS, normalWS)));
    half3 V = SafeNormalize(GetWorldSpaceViewDir(input.positionWS));

    // Albedo
    half3 albedo = baseSample.rgb;
    half lum = dot(albedo, half3(0.2126h, 0.7152h, 0.0722h));
    half3 skinAlbedo = lerp(lum.xxx, albedo, _SkinSaturation) * _SkinTint.rgb;
    // Sklera (açık pikseller) biraz kırık beyaz: çıplak beyaz göz sert bakar
    half white = saturate((lum - 0.35h) * 3.0h);
    half3 eyeAlbedo = albedo * lerp(half3(1.0h, 1.0h, 1.0h), _ScleraTint.rgb, white);
    albedo = albedo * (silver + mouth * _MouthDarken) + skinAlbedo * skin + eyeAlbedo * eye;

    half metallic = msSample.r * _Metallic;
    half smoothness = msSample.a * _Smoothness;
    smoothness = lerp(smoothness, _SkinSmoothness, skin);
    smoothness = lerp(smoothness, _EyeSmoothness, eye);
    half alpha = 1.0h;

    BRDFData brdf;
    InitializeBRDFData(albedo, metallic, half3(0.0h, 0.0h, 0.0h), smoothness, alpha, brdf);
    brdf.specular *= lerp(1.0h, _SkinSpecular, skin);

    // Göz: üst kapağın gölgesi (göz küresinin üst kısmı) ve ağız içi: dolaylı ışık da karartılır
    half lid = 1.0h - _EyeLidShadow * smoothstep(0.0h, 0.4h, N.y) * eye;
    half occlusion = lid * lerp(1.0h, _MouthDarken, mouth);

    // Ortam ışığı (SH) + yansıma
    half3 bakedGI = SampleSH(N);
    half3 reflectVector = reflect(-V, N);
    half NoV = saturate(dot(N, V));
    half fresnelTerm = Pow4(1.0h - NoV);
    half3 indirectSpecular = GlossyEnvironmentReflection(reflectVector, brdf.perceptualRoughness, occlusion);
    half3 color = EnvironmentBRDF(brdf, bakedGI * occlusion, indirectSpecular, fresnelTerm);

    // Ana ışık
    float4 shadowCoord = TransformWorldToShadowCoord(input.positionWS);
    Light mainLight = GetMainLight(shadowCoord);
    color += TeacherDirectLight(mainLight, brdf, N, V, skin) * lid;

    // Ek ışıklar (dolgu, arka ışık)
#if defined(_ADDITIONAL_LIGHTS)
    uint lightCount = GetAdditionalLightsCount();
    for (uint i = 0u; i < lightCount; ++i)
    {
        Light light = GetAdditionalLight(i, input.positionWS);
        color += TeacherDirectLight(light, brdf, N, V, skin) * lid;
    }
#endif

    // Cilt: sıcak kenar ışığı (ışığın kulak/yanak kenarından sızması)
    half rim = pow(1.0h - NoV, _RimPower) * _RimStrength * skin;
    color += rim * _RimColor.rgb * (bakedGI + mainLight.color * 0.3h);

    // Göz: kameraya göre sabit yumuşak kutu ışığının korneadaki parıltısı
    // (keskin üs: yarım hassasiyette bantlanmasın diye float)
    float3 catchWS = normalize(mul((float3x3)UNITY_MATRIX_I_V, _CatchDir.xyz));
    float3 H = SafeNormalize(catchWS + (float3)V);
    float catchlight = pow(saturate(dot((float3)N, H)), (float)_CatchPower) * _CatchIntensity * eye;
    color += (half)catchlight;

    return half4(color, 1.0h);
}

#endif

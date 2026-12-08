// Öğretmen cildi + gözler + ağız içi (URP, mobil). URP/Lit ile aynı dokular ve adlar
// (_BaseMap, _BumpMap, _MetallicGlossMap: R metalik, A pürüzsüzlük).
//
// Atlasta bölgeler UV dikdörtgenleriyle seçilir (Tools/blender/teacher_spec.py ATLAS):
//   _SkinRect   : cilt  -> yarı saydam etkisi: wrap aydınlatma, gölge sınırında kırmızımsı saçılma,
//                          hafif sıcak kenar ışığı (rim), doygunluk ve pürüzsüzlük ayarı
//   _EyeRect    : göz   -> sabit kamera yönlü kornea parıltısı (catchlight), sklera tonu, üst kapak gölgesi
//   _SilverRect : küpe  -> düz PBR
//   geri kalan  : ağız içi (diş, dil) -> karartma (ışın izlemedeki kapalılık yerine)
// Dikdörtgen (u0, v0, u1, v1); boş bölge için (0,0,0,0).
//
// Maliyet: tek geçiş, 3 doku örneği, ana ışık + en fazla 4 ek ışık (Forward). Shader Graph yerine elle
// yazıldı: değişken sayısı az, ALU sayısı belli, ucuz Android'de URP/Lit ile aynı mertebede.
Shader "Umman Mekdep/Teacher Skin"
{
    Properties
    {
        [MainTexture] _BaseMap("Renk (Base Map)", 2D) = "white" {}
        [MainColor] _BaseColor("Renk çarpanı", Color) = (1, 1, 1, 1)
        [Normal] _BumpMap("Normal", 2D) = "bump" {}
        _BumpScale("Normal gücü", Float) = 1.0
        _MetallicGlossMap("Metalik (R) / Pürüzsüzlük (A)", 2D) = "black" {}
        _Metallic("Metalik çarpanı", Range(0, 1)) = 1.0
        _Smoothness("Pürüzsüzlük çarpanı", Range(0, 2)) = 1.0

        [Header(Bolgeler UV u0 v0 u1 v1)]
        _SkinRect("Cilt", Vector) = (0, 0, 1, 1)
        _EyeRect("Göz", Vector) = (0, 0, 0, 0)
        _SilverRect("Gümüş", Vector) = (0, 0, 0, 0)

        [Header(Cilt)]
        _SkinSaturation("Doygunluk", Range(0, 1.5)) = 0.82
        _SkinTint("Ton", Color) = (1, 0.98, 0.97, 1)
        _SkinSmoothness("Pürüzsüzlük (cilt)", Range(0, 1)) = 0.4
        _SkinSpecular("Yansıma gücü (F0 0.04 çarpanı)", Range(0, 1.5)) = 0.7
        _Wrap("Wrap (yumuşak gölge geçişi)", Range(0, 1)) = 0.45
        _ScatterColor("Saçılma rengi", Color) = (0.85, 0.28, 0.16, 1)
        _ScatterStrength("Saçılma gücü", Range(0, 1)) = 0.45
        _RimColor("Kenar ışığı rengi", Color) = (1, 0.8, 0.7, 1)
        _RimStrength("Kenar ışığı gücü", Range(0, 1)) = 0.16
        _RimPower("Kenar ışığı keskinliği", Range(1, 8)) = 3.5

        [Header(Goz)]
        _ScleraTint("Sklera tonu", Color) = (0.9, 0.87, 0.85, 1)
        _EyeLidShadow("Üst kapak gölgesi", Range(0, 1)) = 0.45
        _EyeSmoothness("Pürüzsüzlük (göz)", Range(0, 1)) = 0.92
        _CatchDir("Parıltı yönü (görüş uzayı)", Vector) = (-0.35, 0.4, 1, 0)
        _CatchPower("Parıltı keskinliği", Range(50, 4000)) = 900
        _CatchIntensity("Parıltı gücü", Range(0, 4)) = 1.6

        [Header(Agiz ici)]
        _MouthDarken("Diş ve dil karartma", Range(0, 1)) = 0.72

        _Cutoff("Alfa kesim (kullanılmaz)", Range(0, 1)) = 0.5
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        LOD 300

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4 _BaseColor;
            half _BumpScale;
            half _Metallic;
            half _Smoothness;
            float4 _SkinRect;
            float4 _EyeRect;
            float4 _SilverRect;
            half _SkinSaturation;
            half4 _SkinTint;
            half _SkinSmoothness;
            half _SkinSpecular;
            half _Wrap;
            half4 _ScatterColor;
            half _ScatterStrength;
            half4 _RimColor;
            half _RimStrength;
            half _RimPower;
            half4 _ScleraTint;
            half _EyeLidShadow;
            half _EyeSmoothness;
            float4 _CatchDir;
            half _CatchPower;
            half _CatchIntensity;
            half _MouthDarken;
            half _Cutoff;
        CBUFFER_END
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }

            Cull Back
            ZWrite On

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex Vert
            #pragma fragment Frag

            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "TeacherSkinForward.hlsl"
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }

            ZWrite On
            ZTest LEqual
            ColorMask 0
            Cull Back

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex ShadowVert
            #pragma fragment ShadowFrag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;
            float3 _LightPosition;

            struct ShadowAttributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
            };

            float4 ShadowVert(ShadowAttributes input) : SV_POSITION
            {
                float3 positionWS = TransformObjectToWorld(input.positionOS.xyz);
                float3 normalWS = TransformObjectToWorldNormal(input.normalOS);
            #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                float3 lightDirectionWS = normalize(_LightPosition - positionWS);
            #else
                float3 lightDirectionWS = _LightDirection;
            #endif
                float4 positionCS = TransformWorldToHClip(ApplyShadowBias(positionWS, normalWS, lightDirectionWS));
            #if UNITY_REVERSED_Z
                positionCS.z = min(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #else
                positionCS.z = max(positionCS.z, UNITY_NEAR_CLIP_VALUE);
            #endif
                return positionCS;
            }

            half4 ShadowFrag() : SV_Target
            {
                return 0;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }

            ZWrite On
            ColorMask R
            Cull Back

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex DepthVert
            #pragma fragment DepthFrag

            float4 DepthVert(float4 positionOS : POSITION) : SV_POSITION
            {
                return TransformObjectToHClip(positionOS.xyz);
            }

            half DepthFrag() : SV_Target
            {
                return 0;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }

            ZWrite On
            Cull Back

            HLSLPROGRAM
            #pragma target 2.0
            #pragma vertex DepthNormalsVert
            #pragma fragment DepthNormalsFrag

            struct DnAttributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
            };

            struct DnVaryings
            {
                float4 positionCS : SV_POSITION;
                half3 normalWS : TEXCOORD0;
            };

            DnVaryings DepthNormalsVert(DnAttributes input)
            {
                DnVaryings o;
                o.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                o.normalWS = TransformObjectToWorldNormal(input.normalOS);
                return o;
            }

            half4 DepthNormalsFrag(DnVaryings input) : SV_Target
            {
                return half4(NormalizeNormalPerPixel(input.normalWS), 0.0);
            }
            ENDHLSL
        }
    }

    FallBack "Universal Render Pipeline/Lit"
}

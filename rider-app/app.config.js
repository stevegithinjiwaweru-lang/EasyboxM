const app = require('./app.json')

module.exports = ({ config }) => {
  const isEasBuild = Boolean(process.env.EAS_BUILD_PROFILE)
  const isProductionBuild =
    process.env.EAS_BUILD_PROFILE === 'production' ||
    process.env.NODE_ENV === 'production'
  const developmentDefault = 'http://10.0.2.2:8000/api'
  const apiBaseUrl =
    process.env.EXPO_PUBLIC_API_BASE_URL ||
    (!isEasBuild && !isProductionBuild ? developmentDefault : undefined)

  if ((isEasBuild || isProductionBuild) && !apiBaseUrl) {
    throw new Error(
      'Set EXPO_PUBLIC_API_BASE_URL to the reachable Easybox API before starting an EAS build.',
    )
  }
  if (isProductionBuild && apiBaseUrl && !apiBaseUrl.startsWith('https://')) {
    throw new Error('Production builds require an HTTPS EXPO_PUBLIC_API_BASE_URL.')
  }

  return {
    ...config,
    ...app.expo,
    android: {
      ...app.expo.android,
      blockedPermissions: [...new Set(app.expo.android.blockedPermissions || [])],
    },
    extra: {
      ...config.extra,
      apiBaseUrl,
    },
  }
}

using System.Threading.RateLimiting;

namespace TaskManager.Deployment;

internal static class RenderHosting
{
    public static bool Configure(WebApplicationBuilder builder)
    {
        if (!builder.Environment.IsProduction() || !builder.Configuration.GetValue<bool>("Deployment:Render"))
            return false;

        var origins = builder.Configuration.GetSection("Cors:AllowedOrigins").Get<string[]>() ?? [];
        if (origins.Length == 0 || origins.Any(origin =>
                !Uri.TryCreate(origin, UriKind.Absolute, out var uri) ||
                uri.Scheme != Uri.UriSchemeHttps ||
                uri.GetLeftPart(UriPartial.Authority) != origin ||
                uri.UserInfo.Length != 0))
            throw new InvalidOperationException("Configure origens HTTPS exatas em Cors:AllowedOrigins.");

        if (builder.Configuration.GetSection("GestorInicial").GetChildren()
            .Any(item => !string.IsNullOrWhiteSpace(item.Value)))
            throw new InvalidOperationException("Remova GestorInicial da configuração pública.");

        if (!int.TryParse(builder.Configuration["PORT"], out var port) || port is < 1 or > 65535)
            throw new InvalidOperationException("Configure PORT com a porta HTTP do serviço.");

        builder.Logging.AddFilter("Microsoft.EntityFrameworkCore", LogLevel.None);
        builder.Logging.AddFilter("Npgsql", LogLevel.None);
        builder.Logging.AddFilter("Microsoft.AspNetCore.Diagnostics", LogLevel.None);
        builder.Logging.AddFilter("TaskManager.CleanArch.WebAPI.Configuration.TaskManagerExceptionHandler", LogLevel.None);
        builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
        builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = 64 * 1024);
        builder.Services.AddCors(options => options.AddDefaultPolicy(policy => policy
            .WithOrigins(origins)
            .WithMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .WithHeaders("Authorization", "Content-Type")));

        // Um limite por instância evita confiar em cabeçalhos de IP enviados pelo cliente.
        builder.Services.AddRateLimiter(options =>
        {
            options.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
            options.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(context =>
                HttpMethods.IsPost(context.Request.Method) &&
                string.Equals(context.Request.Path.Value?.TrimEnd('/'), "/auth/login", StringComparison.OrdinalIgnoreCase)
                    ? RateLimitPartition.GetFixedWindowLimiter("login", _ => new FixedWindowRateLimiterOptions
                    {
                        PermitLimit = 15,
                        Window = TimeSpan.FromSeconds(30),
                        QueueLimit = 0
                    })
                    : RateLimitPartition.GetNoLimiter("other"));
            options.OnRejected = (context, _) =>
            {
                if (context.Lease.TryGetMetadata(MetadataName.RetryAfter, out var delay))
                    context.HttpContext.Response.Headers.RetryAfter =
                        Math.Ceiling(delay.TotalSeconds).ToString(System.Globalization.CultureInfo.InvariantCulture);

                return ValueTask.CompletedTask;
            };
        });

        return true;
    }

    public static void UseRenderHosting(this WebApplication app)
    {
        // O Render redireciona HTTP na borda e encaminha HTTPS ao contêiner por HTTP.
        app.Use((context, next) =>
        {
            context.Request.Scheme = "https";
            return next(context);
        });
        app.UseRouting();
        app.UseCors();
        app.UseRateLimiter();
        app.MapHealthChecks("/health/live", new() { Predicate = _ => false });
    }
}
